"""平台注册中心"""

from typing import Dict, Type, List
from .base import BasePlatformClient

class PlatformRegistry:
    """平台客户端注册中心

    用于动态获取已注册的平台客户端。
    """

    _clients: Dict[str, Type[BasePlatformClient]] = {}

    def register(self, platform_name: str, client_class: Type[BasePlatformClient]) -> None:
        """注册平台客户端

        Args:
            platform_name: 平台名称
            client_class: 客户端类
        """
        self._clients[platform_name] = client_class

    def get_client_class(self, platform_name: str) -> Type[BasePlatformClient]:
        """获取平台客户端类

        Args:
            platform_name: 平台名称

        Returns:
            Type[BasePlatformClient]: 客户端类

        Raises:
            ValueError: 如果平台未注册
        """
        if platform_name not in self._clients:
            raise ValueError(f"Platform '{platform_name}' not registered")
        return self._clients[platform_name]

    def list_platforms(self) -> List[str]:
        """列出所有已注册平台

        Returns:
            List[str]: 已注册平台名称列表
        """
        return list(self._clients.keys())

# 全局单例
registry = PlatformRegistry()