"""平台模块自定义异常"""

class PlatformError(Exception):
    """平台错误基类"""
    pass

class PlatformAuthError(PlatformError):
    """认证错误"""
    pass

class PlatformAPIError(PlatformError):
    """API 调用错误"""
    pass

class PlatformRateLimitError(PlatformAPIError):
    """速率限制错误"""
    def __init__(self, message: str, retry_after: int = 0):
        super().__init__(message)
        self.retry_after = retry_after