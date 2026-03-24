"""抖音 Open API 响应 schemas"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

# 这里根据抖音开放平台 API 响应格式定义 schemas
# 实际字段根据抖音 API 文档调整

class DouyinUserInfo(BaseModel):
    """抖音用户信息响应"""
    user_id: str
    nickname: str
    avatar_url: Optional[str] = None
    follower_count: Optional[int] = None
    following_count: Optional[int] = None
    description: Optional[str] = None

class DouyinPost(BaseModel):
    """抖音帖子响应 - 使用 aweme 格式"""
    aweme_id: str
    desc: Optional[str] = None
    create_time: int
    statistics: dict
    video: Optional[dict] = None

    @property
    def item_id(self) -> str:
        return self.aweme_id

    @property
    def title(self) -> Optional[str]:
        return self.desc

    @property
    def content(self) -> Optional[str]:
        return self.desc

    @property
    def like_count(self) -> int:
        return self.statistics.get('digg_count', 0)

    @property
    def comment_count(self) -> int:
        return self.statistics.get('comment_count', 0)

    @property
    def share_count(self) -> int:
        return self.statistics.get('share_count', 0)

    @property
    def view_count(self) -> int:
        return self.statistics.get('play_count', 0)

    @property
    def cover_url(self) -> Optional[str]:
        if self.video and self.video.get('cover'):
            covers = self.video['cover'].get('url_list', [])
            if covers:
                return covers[0]
        return None

class DouyinComment(BaseModel):
    """抖音评论响应"""
    comment_id: str
    item_id: str
    user_id: str
    nickname: str
    avatar: Optional[str] = None
    content: str
    create_time: int
    like_count: int = 0
    reply_id: Optional[str] = None

class DouyinMessage(BaseModel):
    """抖音私信响应"""
    msg_id: str
    conversation_id: str
    sender_user_id: str
    sender_nickname: Optional[str] = None
    avatar: Optional[str] = None
    content: str
    create_time: int
    is_from_user: bool

class DouyinStats(BaseModel):
    """抖音账号统计响应"""
    follower_count: int
    total_liked: int
    total_viewed: int
    total_posted: int