"""平台数据模块 API Pydantic schemas"""

from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List
from typing import Generic, TypeVar

T = TypeVar('T')

# ============ Platform Connection ============

class PlatformConnectionCreate(BaseModel):
    """创建平台连接请求"""
    platform_name: str
    auth_type: str
    access_token: str
    refresh_token: Optional[str] = None
    expires_at: Optional[datetime] = None

class PlatformConnectionResponse(BaseModel):
    """平台连接响应"""
    connection_id: str
    platform_name: str
    auth_type: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# ============ Sync ============

class SyncTriggerRequest(BaseModel):
    """触发同步请求"""
    sync_type: str = "full"  # full / incremental

class SyncStatusResponse(BaseModel):
    """同步状态响应"""
    sync_id: str
    connection_id: str
    sync_type: str
    posts_synced: int
    comments_synced: int
    messages_synced: int
    started_at: datetime
    completed_at: Optional[datetime]
    status: str  # in_progress / success / failed / partial
    error_message: Optional[str]

    class Config:
        from_attributes = True

class SyncResult(BaseModel):
    """同步结果返回（内部服务使用）"""
    sync_id: str
    success: bool
    posts_synced: int = 0
    comments_synced: int = 0
    messages_synced: int = 0
    error_message: Optional[str] = None

# ============ Data ============

class PostResponse(BaseModel):
    """帖子响应"""
    post_id: str
    connection_id: str
    platform_post_id: str
    title: Optional[str]
    content: str
    created_at_platform: datetime
    updated_at_platform: Optional[datetime]
    likes_count: int
    comments_count: int
    shares_count: int
    views_count: int
    cover_url: Optional[str]
    post_url: str
    synced_at: datetime

    class Config:
        from_attributes = True

class CommentResponse(BaseModel):
    """评论响应"""
    comment_id: str
    connection_id: str
    post_id: str
    platform_comment_id: str
    platform_user_id: str
    user_name: Optional[str]
    user_avatar: Optional[str]
    content: str
    created_at_platform: datetime
    updated_at_platform: Optional[datetime]
    likes_count: int
    reply_to_comment_id: Optional[str]
    synced_at: datetime

    class Config:
        from_attributes = True

class MessageResponse(BaseModel):
    """私信响应"""
    message_id: str
    connection_id: str
    conversation_id: str
    platform_message_id: str
    platform_sender_id: str
    sender_name: Optional[str]
    content: str
    created_at_platform: datetime
    is_from_user: bool
    synced_at: datetime

    class Config:
        from_attributes = True

class PlatformStatsResponse(BaseModel):
    """平台统计响应"""
    total_followers: int
    total_likes: int
    total_views: int
    total_posts: int
    total_comments: int
    last_updated: datetime

    class Config:
        from_attributes = True

# ============ Reply / Send ============

class ReplyCommentRequest(BaseModel):
    """回复评论请求"""
    content: str

class SendMessageRequest(BaseModel):
    """发送私信请求"""
    content: str

# ============ List Requests ============

class PlatformListResponse(BaseModel):
    """已注册平台列表响应"""
    platforms: List[str]
    total: int

    class Config:
        from_attributes = True

class ListResponse(BaseModel, Generic[T]):
    """通用列表响应"""
    items: List[T]
    total: int
    limit: int
    offset: int


# ============ Generic Wrappers ============

class GenericResponse(BaseModel, Generic[T]):
    """通用API响应格式"""
    code: int
    data: Optional[T] = None
    message: Optional[str] = None


class PlatformConnectionListResponse(BaseModel):
    """平台连接列表响应"""
    total: int
    items: List[PlatformConnectionResponse]

    class Config:
        from_attributes = True


class PostListResponse(BaseModel):
    """帖子列表响应"""
    total: int
    items: List[PostResponse]

    class Config:
        from_attributes = True


class CommentListResponse(BaseModel):
    """评论列表响应"""
    total: int
    items: List[CommentResponse]

    class Config:
        from_attributes = True


class MessageListResponse(BaseModel):
    """私信列表响应"""
    total: int
    items: List[MessageResponse]

    class Config:
        from_attributes = True
