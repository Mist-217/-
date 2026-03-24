"""平台客户端抽象基类"""

from abc import ABC, abstractmethod
from typing import List, Optional
from .types import (
    Post,
    Comment,
    DirectMessage,
    UserInfo,
    PlatformStats,
    PlatformAuth,
)

class BasePlatformClient(ABC):
    """平台客户端抽象基类

    所有平台客户端必须实现此接口。
    """

    @abstractmethod
    async def authenticate(self) -> PlatformAuth:
        """认证 - 返回访问令牌

        Returns:
            PlatformAuth: 认证信息包含访问令牌
        """
        pass

    @abstractmethod
    async def refresh_token(self) -> PlatformAuth:
        """刷新访问令牌

        仅 OAuth 模式需要，token 模式可抛出 NotImplementedError

        Returns:
            PlatformAuth: 新的认证信息
        """
        pass

    @abstractmethod
    async def get_posts(self, limit: int = 50, offset: int = 0) -> List[Post]:
        """获取账号发布的帖子列表

        Args:
            limit: 最大返回数量
            offset: 偏移量

        Returns:
            List[Post]: 帖子列表
        """
        pass

    @abstractmethod
    async def get_post_comments(self, post_id: str, limit: int = 100) -> List[Comment]:
        """获取指定帖子的评论列表

        Args:
            post_id: 平台帖子ID
            limit: 最大返回数量

        Returns:
            List[Comment]: 评论列表
        """
        pass

    @abstractmethod
    async def get_direct_messages(self, limit: int = 100) -> List[DirectMessage]:
        """获取私信消息列表

        Args:
            limit: 最大返回数量

        Returns:
            List[DirectMessage]: 私信列表
        """
        pass

    @abstractmethod
    async def get_user_info(self, user_id: str) -> Optional[UserInfo]:
        """获取用户信息

        Args:
            user_id: 平台用户ID

        Returns:
            Optional[UserInfo]: 用户信息，找不到返回 None
        """
        pass

    @abstractmethod
    async def get_stats(self) -> PlatformStats:
        """获取账号统计数据

        Returns:
            PlatformStats: 统计数据 (粉丝、点赞、浏览等)
        """
        pass

    @abstractmethod
    async def reply_comment(self, comment_id: str, content: str) -> bool:
        """回复评论

        Args:
            comment_id: 平台评论ID
            content: 回复内容

        Returns:
            bool: 是否成功
        """
        pass

    @abstractmethod
    async def send_direct_message(self, user_id: str, content: str) -> bool:
        """发送私信

        Args:
            user_id: 目标用户ID
            content: 消息内容

        Returns:
            bool: 是否成功
        """
        pass

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """返回平台名称

        Returns:
            str: 平台名称 (douyin, xiaohongshu, etc.)
        """
        pass