"""加密工具 - 用于加密存储平台访问令牌"""

from cryptography.fernet import Fernet
from app.core.config import settings

# 初始化Fernet加密实例
fernet = Fernet(settings.DATA_ENCRYPTION_KEY.encode())


def encrypt_token(plain_token: str) -> str:
    """加密令牌

    Args:
        plain_token: 明文令牌

    Returns:
        加密后的令牌字符串 (base64编码)
    """
    if not plain_token:
        return ""
    return fernet.encrypt(plain_token.encode()).decode()


def decrypt_token(encrypted_token: str) -> str:
    """解密令牌

    Args:
        encrypted_token: 加密后的令牌

    Returns:
        解密后的明文令牌
    """
    if not encrypted_token:
        return ""
    return fernet.decrypt(encrypted_token.encode()).decode()
