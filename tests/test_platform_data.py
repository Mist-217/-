"""Basic tests for platform data acquisition module"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timedelta

from app.platforms.types import (
    PlatformAuth,
    Post,
    Comment,
    DirectMessage,
    UserInfo,
    PlatformStats,
)
from app.platforms.registry import PlatformRegistry
from app.platforms.errors import (
    PlatformError,
    PlatformAuthError,
    PlatformAPIError,
    PlatformRateLimitError,
)
from app.core.security import encrypt_token, decrypt_token


class TestEncryption:
    """Test token encryption/decryption"""

    def test_encrypt_decrypt_roundtrip(self):
        """Test that encrypting then decrypting returns original token"""
        original_token = "my-test-access-token-12345"
        encrypted = encrypt_token(original_token)
        decrypted = decrypt_token(encrypted)
        assert decrypted == original_token

    def test_encrypt_empty_token(self):
        """Test empty token handling"""
        assert encrypt_token("") == ""
        assert decrypt_token("") == ""

    def test_encrypted_is_different(self):
        """Test that encrypted token is not the same as plaintext"""
        original_token = "test-token"
        encrypted = encrypt_token(original_token)
        assert encrypted != original_token


class TestPlatformTypes:
    """Test that common dataclass types can be instantiated correctly"""

    def test_create_platform_auth(self):
        """Test PlatformAuth dataclass"""
        auth = PlatformAuth(
            access_token="test-token",
            refresh_token="refresh-token",
            expires_at=datetime.utcnow() + timedelta(days=30),
        )
        assert auth.access_token == "test-token"
        assert auth.refresh_token == "refresh-token"

    def test_create_post(self):
        """Test Post dataclass"""
        post = Post(
            post_id="post-123",
            title="Test Post",
            content="This is test content",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
            likes_count=10,
            comments_count=2,
            shares_count=1,
            views_count=100,
            cover_url="https://example.com/cover.jpg",
            post_url="https://example.com/post/123",
        )
        assert post.post_id == "post-123"
        assert post.likes_count == 10

    def test_create_comment(self):
        """Test Comment dataclass"""
        comment = Comment(
            comment_id="comment-456",
            post_id="post-123",
            user_id="user-789",
            user_name="Test User",
            user_avatar="https://example.com/avatar.jpg",
            content="Test comment content",
            created_at=datetime.utcnow(),
            updated_at=None,
            likes_count=10,
        )
        assert comment.comment_id == "comment-456"

    def test_create_message(self):
        """Test DirectMessage dataclass"""
        message = DirectMessage(
            conversation_id="conv-123",
            message_id="msg-456",
            sender_user_id="user-789",
            sender_name="Sender",
            content="Hello world",
            created_at=datetime.utcnow(),
            is_from_user=True,
        )
        assert message.content == "Hello world"

    def test_create_user_info(self):
        """Test UserInfo dataclass"""
        user_info = UserInfo(
            user_id="user-123",
            nickname="Test User",
            avatar_url="https://example.com/avatar.jpg",
            description="This is my bio",
            follower_count=100,
            following_count=50,
        )
        assert user_info.user_id == "user-123"

    def test_create_platform_stats(self):
        """Test PlatformStats dataclass"""
        stats = PlatformStats(
            total_followers=500,
            total_likes=1000,
            total_views=10000,
            total_posts=100,
            total_comments=50,
            last_updated=datetime.utcnow(),
        )
        assert stats.total_posts == 100


class TestPlatformRegistry:
    """Test platform registry singleton"""

    def test_register_and_get(self):
        """Test registering and retrieving a platform client"""
        registry = PlatformRegistry()
        mock_client = Mock()
        registry.register("test_platform", mock_client)
        retrieved = registry.get_client_class("test_platform")
        assert retrieved == mock_client

    def test_list_platforms(self):
        """Test listing registered platforms"""
        registry = PlatformRegistry()
        count_before = len(registry.list_platforms())
        mock_client = Mock()
        registry.register("platform1", mock_client)
        registry.register("platform2", mock_client)
        platforms = registry.list_platforms()
        assert "platform1" in platforms
        assert "platform2" in platforms
        assert len(platforms) == count_before + 2

    def test_get_nonexistent_platform(self):
        """Test getting nonexistent platform raises error"""
        registry = PlatformRegistry()
        with pytest.raises((PlatformError, ValueError)):
            registry.get_client_class("does_not_exist")


class TestExceptions:
    """Test exception hierarchy"""

    def test_base_exception(self):
        """Test PlatformError is base exception"""
        err = PlatformError("Test error")
        assert isinstance(err, Exception)
        assert str(err) == "Test error"

    def test_auth_exception(self):
        """Test PlatformAuthError inherits from PlatformError"""
        err = PlatformAuthError("Auth failed")
        assert isinstance(err, PlatformError)
        assert isinstance(err, Exception)

    def test_api_exception(self):
        """Test PlatformAPIError inherits from PlatformError"""
        err = PlatformAPIError("API error")
        assert isinstance(err, PlatformError)

    def test_rate_limit_exception(self):
        """Test PlatformRateLimitError has retry_after"""
        err = PlatformRateLimitError("Rate limited", retry_after=60)
        assert isinstance(err, PlatformError)
        assert err.retry_after == 60

    def test_rate_limit_default_retry_after(self):
        """Test PlatformRateLimitError default retry_after"""
        err = PlatformRateLimitError("Rate limited")
        assert err.retry_after == 0 or err.retry_after is None


class TestDouyinClient:
    """Basic tests for Douyin client structure"""

    def test_imports_and_registration(self):
        """Test that DouyinClient is registered correctly"""
        # Only test if tenacity is available
        try:
            from app.platforms.douyin import DouyinClient
            from app.platforms import registry
            # Should be registered in the registry
            client_class = registry.get_client_class("douyin")
            assert client_class is DouyinClient
        except ImportError:
            # Skip if dependencies not installed
            pytest.skip("tenacity not installed, skipping Douyin tests")

    def test_create_client(self):
        """Test that DouyinClient can be instantiated"""
        try:
            from app.platforms.douyin.client import DouyinClient
            client = DouyinClient(
                access_token="test-access-token",
                refresh_token="test-refresh-token",
            )
            assert client.platform_name == "douyin"
            assert client._access_token == "test-access-token"
        except ImportError:
            pytest.skip("tenacity not installed, skipping Douyin tests")

    def test_create_client_empty_access_token_raises(self):
        """Test that empty access token raises error on creation"""
        try:
            from app.platforms.douyin.client import DouyinClient
            from app.platforms.errors import PlatformAuthError
            with pytest.raises(PlatformAuthError, match="Access token cannot be empty"):
                DouyinClient(access_token="")
        except ImportError:
            pytest.skip("tenacity not installed, skipping Douyin tests")
