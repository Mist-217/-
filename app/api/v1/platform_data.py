"""
平台数据获取 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services.platform_data_service import PlatformDataService
from app.models.platform_data import PlatformConnection, SyncHistory
from app.schemas.platform_data import (
    PlatformConnectionCreate,
    PlatformConnectionResponse,
    PlatformConnectionListResponse,
    SyncTriggerRequest,
    SyncStatusResponse,
    PostListResponse,
    CommentListResponse,
    MessageListResponse,
    PlatformListResponse,
    ReplyCommentRequest,
    SendMessageRequest,
    GenericResponse,
)
from app.platforms import registry

router = APIRouter(prefix="/platform-data", tags=["platform-data"])


@router.post("/connections", summary="创建平台连接", response_model=GenericResponse[PlatformConnectionResponse])
async def create_platform_connection(
    connection_in: PlatformConnectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """创建新的平台连接，存储加密后的访问令牌"""
    try:
        service = PlatformDataService(db)
        connection = await service.create_connection(
            user_id=current_user.user_id,
            connection_in=connection_in,
        )
        return {
            "code": 0,
            "data": PlatformConnectionResponse.model_validate(connection),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/connections", summary="获取用户的平台连接列表", response_model=GenericResponse[PlatformConnectionListResponse])
async def list_platform_connections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取当前用户所有激活的平台连接"""
    service = PlatformDataService(db)
    connections = await service.list_connections(current_user.user_id)
    return {
        "code": 0,
        "data": PlatformConnectionListResponse(
            total=len(connections),
            items=[PlatformConnectionResponse.model_validate(c) for c in connections],
        ),
    }


@router.delete("/connections/{connection_id}", summary="删除平台连接", response_model=GenericResponse[dict])
async def delete_platform_connection(
    connection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删除平台连接（标记为非激活）"""
    service = PlatformDataService(db)
    success = await service.delete_connection(connection_id, current_user.user_id)
    if not success:
        raise HTTPException(status_code=404, detail="连接不存在或无权限")
    return {
        "code": 0,
        "data": {"message": "已删除连接"},
    }


@router.post("/sync/{connection_id}", summary="触发数据同步", response_model=GenericResponse[SyncStatusResponse])
async def trigger_sync(
    connection_id: str,
    sync_request: SyncTriggerRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """触发数据同步（全量或增量），同步在后台运行"""
    service = PlatformDataService(db)
    sync_history = await service.start_sync(
        connection_id=connection_id,
        user_id=current_user.user_id,
        sync_type=sync_request.sync_type,
    )
    if not sync_history:
        raise HTTPException(status_code=404, detail="连接不存在或无权限")

    # 添加后台任务
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.core.database import async_get_db

    # Note: Since FastAPI supports dependency injection for background tasks differently,
    # we create the async session manually within the task
    async def run_sync_task():
        async for session in async_get_db():
            service_async = PlatformDataService(session)
            await service_async.run_sync(
                sync_id=sync_history.sync_id,
                connection_id=connection_id,
                sync_type=sync_request.sync_type,
            )
            break

    background_tasks.add_task(run_sync_task)

    return {
        "code": 0,
        "data": SyncStatusResponse.model_validate(sync_history),
    }


@router.get("/sync/{sync_id}", summary="获取同步状态", response_model=GenericResponse[SyncStatusResponse])
async def get_sync_status(
    sync_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取同步任务的当前状态"""
    service = PlatformDataService(db)
    sync_status = await service.get_sync_status(sync_id, current_user.user_id)
    if not sync_status:
        raise HTTPException(status_code=404, detail="同步任务不存在")
    return {
        "code": 0,
        "data": SyncStatusResponse.model_validate(sync_status),
    }


@router.get("/posts/{connection_id}", summary="获取已同步帖子列表", response_model=GenericResponse[PostListResponse])
async def list_acquired_posts(
    connection_id: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取已同步的帖子列表，按创建时间倒序排列"""
    service = PlatformDataService(db)
    posts = await service.list_posts(
        connection_id=connection_id,
        user_id=current_user.user_id,
        limit=limit,
        offset=offset,
    )
    return {
        "code": 0,
        "data": PostListResponse(
            total=len(posts),
            items=posts,
        ),
    }


@router.get("/comments/{post_id}", summary="获取帖子评论列表", response_model=GenericResponse[CommentListResponse])
async def list_post_comments(
    post_id: str,
    connection_id: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取指定帖子的所有评论，按创建时间升序排列"""
    service = PlatformDataService(db)
    comments = await service.list_comments(
        post_id=post_id,
        connection_id=connection_id,
        user_id=current_user.user_id,
        limit=limit,
        offset=offset,
    )
    return {
        "code": 0,
        "data": CommentListResponse(
            total=len(comments),
            items=comments,
        ),
    }


@router.get("/messages/{connection_id}", summary="获取已同步私信列表", response_model=GenericResponse[MessageListResponse])
async def list_acquired_messages(
    connection_id: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取已同步的私信列表，按创建时间倒序排列"""
    service = PlatformDataService(db)
    messages = await service.list_messages(
        connection_id=connection_id,
        user_id=current_user.user_id,
        limit=limit,
        offset=offset,
    )
    return {
        "code": 0,
        "data": MessageListResponse(
            total=len(messages),
            items=messages,
        ),
    }


@router.post("/comments/{comment_id}/reply", summary="回复评论", response_model=GenericResponse[dict])
async def reply_to_comment(
    comment_id: str,
    connection_id: str,
    request: ReplyCommentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """在平台上回复已获取的评论"""
    service = PlatformDataService(db)
    result = await service.reply_comment(
        comment_id=comment_id,
        connection_id=connection_id,
        user_id=current_user.user_id,
        content=request.content,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="评论不存在或无权限")
    return {
        "code": 0,
        "data": result,
    }


@router.post("/messages/{platform_user_id}", summary="发送私信", response_model=GenericResponse[dict])
async def send_direct_message(
    platform_user_id: str,
    connection_id: str,
    request: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """在平台上给用户发送私信"""
    service = PlatformDataService(db)
    result = await service.send_direct_message(
        receiver_platform_user_id=platform_user_id,
        connection_id=connection_id,
        user_id=current_user.user_id,
        content=request.content,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="连接不存在或无权限")
    return {
        "code": 0,
        "data": result,
    }


@router.get("/platforms", summary="获取已注册平台列表", response_model=GenericResponse[PlatformListResponse])
async def list_registered_platforms(
    current_user: User = Depends(get_current_user),
):
    """列出所有已注册的平台"""
    platforms = registry.list_platforms()
    return {
        "code": 0,
        "data": PlatformListResponse(
            platforms=platforms,
            total=len(platforms),
        ),
    }
