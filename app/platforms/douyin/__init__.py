"""抖音平台客户端"""

from .client import DouyinClient
from app.platforms import registry

# 注册到注册中心
registry.register("douyin", DouyinClient)

__all__ = ["DouyinClient"]