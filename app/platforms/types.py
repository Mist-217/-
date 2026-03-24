"""公共数据类型定义"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class PlatformAuth:
    """平台认证信息"""
    access_token: str
    refresh_token: Optional[str] = None
    expires_at: Optional[datetime] = None
    token_type: str = "Bearer"

@dataclass
class Post:
    """帖子数据"""
    post_id: str
    title: Optional[str]
    content: str
    created_at: datetime
    updated_at: Optional[datetime]  # 平台端更新时间 - 用于增量同步
    likes_count: int
    comments_count: int
    shares_count: int
    views_count: int
    cover_url: Optional[str]
    post_url: str

@dataclass
class Comment:
    """评论数据"""
    comment_id: str
    post_id: str
    user_id: str
    user_name: Optional[str]
    user_avatar: Optional[str]
    content: str
    created_at: datetime
    updated_at: Optional[datetime]  # 平台端更新时间 - 用于增量同步
    likes_count: int
    reply_to_comment_id: Optional[str] = None

@dataclass
class DirectMessage:
    """私信消息"""
    message_id: str
    conversation_id: str
    sender_user_id: str
    sender_name: Optional[str]
    content: str
    created_at: datetime
    is_from_user: bool

@dataclass
class UserInfo:
    """用户信息"""
    user_id: str
    nickname: str
    avatar_url: Optional[str] = None
    follower_count: Optional[int] = None
    following_count: Optional[int] = None
    description: Optional[str] = None

@dataclass
class PlatformStats:
    """平台账号统计"""
    total_followers: int
    total_likes: int
    total_views: int
    total_posts: int
    total_comments: int
    last_updated: datetime