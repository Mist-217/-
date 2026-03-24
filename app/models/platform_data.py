"""平台数据相关数据库模型"""

from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey, Integer, UniqueConstraint
from datetime import datetime
from . import Base

class PlatformConnection(Base):
    """平台连接 - 存储用户绑定的平台账号连接信息"""

    __tablename__ = "platform_connections"

    connection_id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.user_id"), nullable=False, index=True)
    platform_name = Column(String, nullable=False, index=True)
    auth_type = Column(String, nullable=False)  # oauth / token
    access_token_encrypted = Column(String, nullable=False)
    refresh_token_encrypted = Column(String)
    expires_at = Column(DateTime)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class AcquiredPost(Base):
    """已获取帖子 - 存储从平台获取的帖子数据"""

    __tablename__ = "acquired_posts"

    post_id = Column(String, primary_key=True, index=True)
    connection_id = Column(String, ForeignKey("platform_connections.connection_id"), nullable=False, index=True)
    platform_post_id = Column(String, nullable=False, index=True)
    title = Column(String)
    content = Column(Text)
    created_at_platform = Column(DateTime, nullable=False)
    updated_at_platform = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    likes_count = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    shares_count = Column(Integer, default=0)
    views_count = Column(Integer, default=0)
    cover_url = Column(String)
    post_url = Column(String)
    synced_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("connection_id", "platform_post_id", name="uix_connection_platform_post"),
    )

class AcquiredComment(Base):
    """已获取评论 - 存储从平台获取的评论数据"""

    __tablename__ = "acquired_comments"

    comment_id = Column(String, primary_key=True, index=True)
    connection_id = Column(String, ForeignKey("platform_connections.connection_id"), nullable=False, index=True)
    post_id = Column(String, ForeignKey("acquired_posts.post_id"), nullable=False, index=True)
    platform_comment_id = Column(String, nullable=False)
    platform_user_id = Column(String, nullable=False)
    user_name = Column(String)
    user_avatar = Column(String)
    content = Column(Text, nullable=False)
    created_at_platform = Column(DateTime, nullable=False)
    updated_at_platform = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    likes_count = Column(Integer, default=0)
    reply_to_comment_id = Column(String)
    synced_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("connection_id", "platform_comment_id", name="uix_connection_platform_comment"),
    )

class AcquiredMessage(Base):
    """已获取私信 - 存储从平台获取的私信数据"""

    __tablename__ = "acquired_messages"

    message_id = Column(String, primary_key=True, index=True)
    connection_id = Column(String, ForeignKey("platform_connections.connection_id"), nullable=False, index=True)
    conversation_id = Column(String, nullable=False, index=True)
    platform_message_id = Column(String, nullable=False)
    platform_sender_id = Column(String, nullable=False)
    sender_name = Column(String)
    content = Column(Text, nullable=False)
    created_at_platform = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    is_from_user = Column(Boolean, nullable=False)
    synced_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("connection_id", "platform_message_id", name="uix_connection_platform_message"),
    )

class SyncHistory(Base):
    """同步历史 - 记录每次同步操作"""

    __tablename__ = "sync_history"

    sync_id = Column(String, primary_key=True, index=True)
    connection_id = Column(String, ForeignKey("platform_connections.connection_id"), nullable=False, index=True)
    sync_type = Column(String, nullable=False)  # full / incremental
    posts_synced = Column(Integer, default=0)
    comments_synced = Column(Integer, default=0)
    messages_synced = Column(Integer, default=0)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime)
    status = Column(String, nullable=False, default="in_progress")  # in_progress / success / failed / partial
    error_message = Column(Text)