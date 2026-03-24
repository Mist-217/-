"""平台数据获取模块 - 第三方平台后台数据获取"""

from .base import BasePlatformClient
from .types import (
    PlatformAuth,
    Post,
    Comment,
    DirectMessage,
    UserInfo,
    PlatformStats,
)
from .errors import (
    PlatformError,
    PlatformAuthError,
    PlatformAPIError,
    PlatformRateLimitError,
)
from .registry import registry, PlatformRegistry

__all__ = [
    # Base
    "BasePlatformClient",
    # Types
    "PlatformAuth",
    "Post",
    "Comment",
    "DirectMessage",
    "UserInfo",
    "PlatformStats",
    # Errors
    "PlatformError",
    "PlatformAuthError",
    "PlatformAPIError",
    "PlatformRateLimitError",
    # Registry
    "PlatformRegistry",
    "registry",
]