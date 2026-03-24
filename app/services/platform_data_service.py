"""平台数据同步业务服务"""

import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.platform_data import (
    PlatformConnection,
    AcquiredPost,
    AcquiredComment,
    AcquiredMessage,
    SyncHistory,
)
from app.schemas.platform_data import (
    PlatformConnectionCreate,
    SyncResult,
)
from app.platforms import (
    registry,
    BasePlatformClient,
    PlatformAuth,
    Post,
    Comment,
    DirectMessage,
)
from app.core.security import encrypt_token, decrypt_token
from app.platforms.errors import PlatformError


class PlatformDataService:
    """平台数据获取服务 - 处理平台连接管理和数据同步"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_connection(
        self,
        user_id: str,
        connection_in: PlatformConnectionCreate,
    ) -> PlatformConnection:
        """创建平台连接

        Args:
            user_id: 用户ID
            connection_in: 创建连接请求信息

        Returns:
            创建的PlatformConnection对象
        """
        # 加密访问令牌
        access_token_encrypted = encrypt_token(connection_in.access_token)
        refresh_token_encrypted = None
        if connection_in.refresh_token:
            refresh_token_encrypted = encrypt_token(connection_in.refresh_token)

        connection = PlatformConnection(
            connection_id=str(uuid.uuid4()),
            user_id=user_id,
            platform_name=connection_in.platform_name,
            auth_type=connection_in.auth_type,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            expires_at=connection_in.expires_at,
        )

        self.db.add(connection)
        await self.db.commit()
        await self.db.refresh(connection)

        return connection

    async def get_connection(
        self,
        connection_id: str,
        user_id: Optional[str] = None,
    ) -> Optional[PlatformConnection]:
        """获取平台连接"""
        query = select(PlatformConnection).where(
            PlatformConnection.connection_id == connection_id
        )
        if user_id:
            query = query.where(PlatformConnection.user_id == user_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def list_connections(
        self,
        user_id: str,
    ) -> List[PlatformConnection]:
        """列出用户的所有平台连接"""
        query = select(PlatformConnection).where(
            PlatformConnection.user_id == user_id,
            PlatformConnection.is_active == True,
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def delete_connection(
        self,
        connection_id: str,
        user_id: str,
    ) -> bool:
        """软删除平台连接"""
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return False
        connection.is_active = False
        await self.db.commit()
        return True

    def get_client_for_connection(
        self,
        connection: PlatformConnection,
    ) -> BasePlatformClient:
        """从连接信息创建平台客户端

        Decrypts tokens and creates the appropriate client instance
        """
        access_token = decrypt_token(connection.access_token_encrypted)
        refresh_token = None
        if connection.refresh_token_encrypted:
            refresh_token = decrypt_token(connection.refresh_token_encrypted)

        client_class = registry.get_client_class(connection.platform_name)
        client = client_class(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=connection.expires_at,
        )
        return client

    async def start_sync(
        self,
        connection_id: str,
        user_id: str,
        sync_type: str = "full",
    ) -> Optional[SyncHistory]:
        """启动同步任务

        创建同步记录并返回，实际同步在后台执行
        """
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return None

        sync_id = str(uuid.uuid4())
        sync_history = SyncHistory(
            sync_id=sync_id,
            connection_id=connection_id,
            sync_type=sync_type,
            status="in_progress",
        )
        self.db.add(sync_history)
        await self.db.commit()
        await self.db.refresh(sync_history)
        return sync_history

    async def get_sync_status(
        self,
        sync_id: str,
        user_id: Optional[str] = None,
    ) -> Optional[SyncHistory]:
        """获取同步状态"""
        query = select(SyncHistory).where(SyncHistory.sync_id == sync_id)
        if user_id:
            # 需要通过connection_id关联到user_id进行权限验证
            query = (
                query.join(PlatformConnection)
                .where(PlatformConnection.user_id == user_id)
            )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def run_sync(
        self,
        sync_id: str,
        connection_id: str,
        sync_type: str,
    ) -> SyncResult:
        """执行完整同步流程"""
        start_time = datetime.utcnow()
        connection = await self.get_connection(connection_id)
        if not connection:
            return SyncResult(
                sync_id=sync_id,
                success=False,
                error_message=f"Connection {connection_id} not found",
            )

        sync_history = await self.db.get(SyncHistory, sync_id)
        posts_synced = 0
        comments_synced = 0
        messages_synced = 0

        try:
            client = self.get_client_for_connection(connection)

            # 如果有刷新令牌并且token已过期，先刷新
            if client.needs_refresh():
                auth = await client.refresh_token()
                # 更新数据库中的令牌
                if auth.access_token:
                    connection.access_token_encrypted = encrypt_token(auth.access_token)
                if auth.refresh_token:
                    connection.refresh_token_encrypted = encrypt_token(auth.refresh_token)
                if auth.expires_at:
                    connection.expires_at = auth.expires_at
                await self.db.commit()

            # 获取帖子
            last_sync = None
            if sync_type == "incremental":
                # 找到上次成功同步的时间
                last_sync_query = select(SyncHistory.completed_at).where(
                    SyncHistory.connection_id == connection_id,
                    SyncHistory.status == "success",
                ).order_by(SyncHistory.completed_at.desc())
                last_sync_result = await self.db.execute(last_sync_query)
                last_sync = last_sync_result.scalar_one_or_none()

            posts = await self._fetch_all_posts(client, sync_type, last_sync)

            # 保存帖子
            for post in posts:
                await self._upsert_post(connection_id, post)
            posts_synced = len(posts)

            # 获取评论 for each post
            for post in posts:
                comments = await client.get_post_comments(post.post_id)
                for comment in comments:
                    # 找到对应的post_id
                    post_query = select(AcquiredPost.post_id).where(
                        AcquiredPost.connection_id == connection_id,
                        AcquiredPost.platform_post_id == post.post_id,
                    )
                    post_result = await self.db.execute(post_query)
                    db_post_id = post_result.scalar_one_or_none()
                    if db_post_id:
                        await self._upsert_comment(db_post_id, connection_id, comment)
                        comments_synced += 1

            # 获取私信
            messages = await client.get_direct_messages()
            for message in messages:
                await self._upsert_message(connection_id, message)
            messages_synced = len(messages)

            # 完成同步
            sync_history.status = "success"
            sync_history.posts_synced = posts_synced
            sync_history.comments_synced = comments_synced
            sync_history.messages_synced = messages_synced
            sync_history.completed_at = datetime.utcnow()

            await self.db.commit()

            return SyncResult(
                sync_id=sync_id,
                success=True,
                posts_synced=posts_synced,
                comments_synced=comments_synced,
                messages_synced=messages_synced,
            )

        except PlatformError as e:
            sync_history.status = "failed"
            sync_history.error_message = str(e)
            sync_history.completed_at = datetime.utcnow()
            await self.db.commit()

            return SyncResult(
                sync_id=sync_id,
                success=False,
                error_message=str(e),
            )
        except Exception as e:
            sync_history.status = "failed"
            sync_history.error_message = f"Unexpected error: {str(e)}"
            sync_history.completed_at = datetime.utcnow()
            await self.db.commit()

            return SyncResult(
                sync_id=sync_id,
                success=False,
                error_message=f"Unexpected error: {str(e)}",
            )

    async def _fetch_all_posts(
        self,
        client: BasePlatformClient,
        sync_type: str,
        last_sync: Optional[datetime],
    ) -> List[Post]:
        """获取所有帖子，处理分页"""
        all_posts: List[Post] = []
        limit = 50
        offset = 0

        while True:
            posts = await client.get_posts(limit=limit, offset=offset)
            if not posts:
                break

            # 增量同步：只保留更新时间晚于上次同步的数据
            if sync_type == "incremental" and last_sync:
                posts = [p for p in posts if p.updated_at and p.updated_at > last_sync]

            all_posts.extend(posts)

            # 如果返回的帖子少于limit，说明已经到最后一页
            if len(posts) < limit:
                break

            offset += limit

        return all_posts

    async def _upsert_post(
        self,
        connection_id: str,
        post: Post,
    ) -> AcquiredPost:
        """插入或更新帖子"""
        # 先查找是否已存在
        query = select(AcquiredPost).where(
            AcquiredPost.connection_id == connection_id,
            AcquiredPost.platform_post_id == post.platform_post_id,
        )
        result = await self.db.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            # 更新现有记录
            existing.title = post.title
            existing.content = post.content
            existing.updated_at_platform = post.updated_at
            existing.likes_count = post.likes_count
            existing.comments_count = post.comments_count
            existing.shares_count = post.shares_count
            existing.views_count = post.views_count
            existing.cover_url = post.cover_url
            existing.post_url = post.post_url
            existing.synced_at = datetime.utcnow()
            db_post = existing
        else:
            # 插入新记录
            db_post = AcquiredPost(
                post_id=str(uuid.uuid4()),
                connection_id=connection_id,
                platform_post_id=post.post_id,
                title=post.title,
                content=post.content,
                created_at_platform=post.created_at,
                updated_at_platform=post.updated_at,
                likes_count=post.likes_count,
                comments_count=post.comments_count,
                shares_count=post.shares_count,
                views_count=post.views_count,
                cover_url=post.cover_url,
                post_url=post.post_url,
            )
            self.db.add(db_post)

        await self.db.commit()
        await self.db.refresh(db_post)
        return db_post

    async def _upsert_comment(
        self,
        post_id: str,
        connection_id: str,
        comment: Comment,
    ) -> AcquiredComment:
        """插入或更新评论"""
        query = select(AcquiredComment).where(
            AcquiredComment.connection_id == connection_id,
            AcquiredComment.platform_comment_id == comment.comment_id,
        )
        result = await self.db.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            existing.content = comment.content
            existing.updated_at_platform = comment.updated_at
            existing.likes_count = comment.likes_count
            existing.synced_at = datetime.utcnow()
            db_comment = existing
        else:
            db_comment = AcquiredComment(
                comment_id=str(uuid.uuid4()),
                connection_id=connection_id,
                post_id=post_id,
                platform_comment_id=comment.comment_id,
                platform_user_id=comment.user_id,
                user_name=comment.user_name,
                user_avatar=comment.user_avatar,
                content=comment.content,
                created_at_platform=comment.created_at,
                updated_at_platform=comment.updated_at,
                likes_count=comment.likes_count,
                reply_to_comment_id=comment.reply_to_comment_id,
            )
            self.db.add(db_comment)

        await self.db.commit()
        await self.db.refresh(db_comment)
        return db_comment

    async def _upsert_message(
        self,
        connection_id: str,
        message: DirectMessage,
    ) -> AcquiredMessage:
        """插入或更新私信"""
        query = select(AcquiredMessage).where(
            AcquiredMessage.connection_id == connection_id,
            AcquiredMessage.platform_message_id == message.message_id,
        )
        result = await self.db.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            existing.content = message.content
            existing.synced_at = datetime.utcnow()
            db_message = existing
        else:
            db_message = AcquiredMessage(
                message_id=str(uuid.uuid4()),
                connection_id=connection_id,
                conversation_id=message.conversation_id,
                platform_message_id=message.message_id,
                platform_sender_id=message.sender_user_id,
                sender_name=message.sender_name,
                content=message.content,
                created_at_platform=message.created_at,
                is_from_user=message.is_from_user,
            )
            self.db.add(db_message)

        await self.db.commit()
        await self.db.refresh(db_message)
        return db_message

    async def list_posts(
        self,
        connection_id: str,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AcquiredPost]:
        """列出已同步帖子"""
        # 验证用户权限
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return []

        query = select(AcquiredPost).where(
            AcquiredPost.connection_id == connection_id
        ).order_by(AcquiredPost.created_at_platform.desc()).limit(limit).offset(offset)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def list_comments(
        self,
        post_id: str,
        connection_id: str,
        user_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AcquiredComment]:
        """列出帖子的所有评论"""
        # 验证用户权限
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return []

        query = select(AcquiredComment).where(
            AcquiredComment.post_id == post_id
        ).order_by(AcquiredComment.created_at_platform.asc()).limit(limit).offset(offset)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def list_messages(
        self,
        connection_id: str,
        user_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AcquiredMessage]:
        """列出已同步私信"""
        # 验证用户权限
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return []

        query = select(AcquiredMessage).where(
            AcquiredMessage.connection_id == connection_id
        ).order_by(AcquiredMessage.created_at_platform.desc()).limit(limit).offset(offset)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def reply_comment(
        self,
        comment_id: str,
        connection_id: str,
        user_id: str,
        content: str,
    ) -> Optional[Dict[str, Any]]:
        """回复评论"""
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return None

        client = self.get_client_for_connection(connection)
        result = await client.reply_comment(comment_id, content)
        return result

    async def send_direct_message(
        self,
        receiver_platform_user_id: str,
        connection_id: str,
        user_id: str,
        content: str,
    ) -> Optional[Dict[str, Any]]:
        """发送私信"""
        connection = await self.get_connection(connection_id, user_id)
        if not connection:
            return None

        client = self.get_client_for_connection(connection)
        result = await client.send_direct_message(receiver_platform_user_id, content)
        return result

    async def close_client_connection(
        self,
        connection: PlatformConnection,
    ) -> None:
        """关闭客户端连接"""
        client = self.get_client_for_connection(connection)
        await client.close()
