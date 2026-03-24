"""抖音平台客户端实现"""

from datetime import datetime, timedelta
from typing import List, Optional
from httpx import AsyncClient, HTTPError, Response
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
from app.platforms import (
    BasePlatformClient,
    PlatformAuth,
    Post,
    Comment,
    DirectMessage,
    UserInfo,
    PlatformStats,
    PlatformAuthError,
    PlatformAPIError,
    PlatformRateLimitError,
)
from .schemas import (
    DouyinUserInfo,
    DouyinPost,
    DouyinComment,
    DouyinMessage,
    DouyinStats,
)

API_BASE_URL = "https://open.douyin.com"

def should_retry(retry_state):
    """判断是否需要重试"""
    if retry_state.outcome.failed:
        exception = retry_state.outcome.exception()
        # 对 429 异常和 401 异常都可能需要重试
        if isinstance(exception, PlatformRateLimitError):
            return True
        if isinstance(exception, PlatformAuthError):
            # 只有在有刷新令牌的情况下才重试 401
            client_instance = retry_state.args[0] if retry_state.args else None
            return client_instance is not None and client_instance._refresh_token is not None
    return False

def wait_retry(retry_state):
    """自定义等待策略 - 尊重 Retry-After 头部"""
    if retry_state.outcome.failed:
        exception = retry_state.outcome.exception()
        if isinstance(exception, PlatformRateLimitError) and hasattr(exception, 'retry_after'):
            return exception.retry_after
    # 默认指数退避
    return wait_exponential(multiplier=1, min=2, max=10)(retry_state)

class DouyinClient(BasePlatformClient):
    """抖音开放平台客户端

    支持两种认证方式:
    1. OAuth 授权码模式 - 需要 client_key, client_secret, code 换取 token
    2. 直接 Token 模式 - 用户已提供 access_token 直接使用
    """

    def __init__(
        self,
        access_token: str,
        refresh_token: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        client_key: Optional[str] = None,
        client_secret: Optional[str] = None,
    ):
        if not access_token:
            raise PlatformAuthError("Access token cannot be empty")
        self._access_token = access_token
        self._refresh_token = refresh_token
        self._expires_at = expires_at
        self._client_key = client_key
        self._client_secret = client_secret
        self._client = AsyncClient(base_url=API_BASE_URL, timeout=30.0)

    @property
    def platform_name(self) -> str:
        return "douyin"

    async def authenticate(self) -> PlatformAuth:
        """认证 - 如果已有 token 直接返回，否则初始化认证"""
        if self._access_token:
            return PlatformAuth(
                access_token=self._access_token,
                refresh_token=self._refresh_token,
                expires_at=self._expires_at,
            )
        raise PlatformAuthError("No access token provided")

    async def refresh_token(self) -> PlatformAuth:
        """刷新令牌"""
        if not self._refresh_token or not self._client_key or not self._client_secret:
            raise PlatformAuthError("Refresh token not available")

        response = await self._client.get(
            "/oauth/access_token/",
            params={
                "client_key": self._client_key,
                "refresh_token": self._refresh_token,
                "grant_type": "refresh_token",
            }
        )

        if response.status_code == 429:
            raise PlatformRateLimitError("Rate limit exceeded during refresh")
        if response.status_code != 200:
            raise PlatformAPIError(f"Token refresh failed with status: {response.status_code}")

        data = response.json()
        if data.get("error_code") != 0:
            raise PlatformAuthError(f"Refresh failed: {data.get('description')}")

        self._access_token = data["access_token"]
        self._refresh_token = data.get("refresh_token", self._refresh_token)
        expires_in = data.get("expires_in", 86400)
        self._expires_at = datetime.utcnow() + timedelta(seconds=expires_in)

        return PlatformAuth(
            access_token=self._access_token,
            refresh_token=self._refresh_token,
            expires_at=self._expires_at,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_retry,
        retry=should_retry,
    )
    async def _make_request(self, method: str, endpoint: str, **kwargs) -> Response:
        """发送请求带重试，处理 429 Retry-After 和 401 刷新 token"""
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self._access_token}"
        kwargs["headers"] = headers

        response = await self._client.request(method, endpoint, **kwargs)

        if response.status_code == 401:
            # 尝试刷新 token 并在刷新后重试
            try:
                await self.refresh_token()
            except Exception as e:
                raise PlatformAuthError(f"Token refresh failed: {str(e)}") from e
            # 刷新成功后，使用新 token 重试请求
            headers["Authorization"] = f"Bearer {self._access_token}"
            kwargs["headers"] = headers
            response = await self._client.request(method, endpoint, **kwargs)
            # 如果重试后仍然 401，抛出异常
            if response.status_code == 401:
                raise PlatformAuthError("Invalid access token even after refresh")

        if response.status_code == 429:
            retry_after = int(response.headers.get('Retry-After', 0))
            raise PlatformRateLimitError("Rate limit exceeded", retry_after=retry_after)
        if response.status_code >= 500:
            raise PlatformAPIError(f"Server error: {response.status_code}")

        # 检查 API 响应中的 error_code（即使 HTTP 状态是 200 OK）
        data = response.json()
        error_code = data.get("error_code", -1)
        if error_code != 0:
            error_msg = data.get("description", "Unknown error")
            # 检查无效令牌相关的错误码（如 40014）
            if error_code == 40014:
                raise PlatformAuthError(f"Invalid access token: {error_msg}")
            # 检查限流相关的错误码（通常是 429 但可能有其他码）
            elif error_code in [429, 20001]:
                retry_after = data.get("retry_after", 0)
                raise PlatformRateLimitError(f"Rate limit exceeded: {error_msg}", retry_after=retry_after)
            # 其他错误
            else:
                raise PlatformAPIError(f"API error (code: {error_code}): {error_msg}")

        return response

    async def get_posts(self, limit: int = 50, offset: int = 0) -> List[Post]:
        """获取用户发布的视频列表"""
        response = await self._make_request(
            "GET",
            "/api/douyin/v1/video/list/",
            params={"count": limit, "cursor": offset},
        )
        data = response.json()

        posts: List[Post] = []
        for item in data.get("data", {}).get("aweme_list", []):
            douyin_post = DouyinPost(**item)
            posts.append(Post(
                post_id=douyin_post.item_id,
                title=douyin_post.title,
                content=douyin_post.content or "",
                created_at=datetime.fromtimestamp(douyin_post.create_time),
                updated_at=None,
                likes_count=douyin_post.like_count,
                comments_count=douyin_post.comment_count,
                shares_count=douyin_post.share_count,
                views_count=douyin_post.view_count,
                cover_url=douyin_post.cover_url,
                post_url=f"https://www.douyin.com/video/{douyin_post.item_id}",
            ))
        return posts

    async def get_post_comments(self, post_id: str, limit: int = 100) -> List[Comment]:
        """获取帖子评论列表"""
        response = await self._make_request(
            "GET",
            "/api/douyin/v1/video/comment/list/",
            params={"item_id": post_id, "count": limit},
        )
        data = response.json()

        comments: List[Comment] = []
        for item in data.get("data", {}).get("comments", []):
            douyin_comment = DouyinComment(**item)
            comments.append(Comment(
                comment_id=douyin_comment.comment_id,
                post_id=post_id,
                user_id=douyin_comment.user_id,
                user_name=douyin_comment.nickname,
                user_avatar=douyin_comment.avatar,
                content=douyin_comment.content,
                created_at=datetime.fromtimestamp(douyin_comment.create_time),
                updated_at=None,
                likes_count=douyin_comment.like_count,
                reply_to_comment_id=douyin_comment.reply_id,
            ))
        return comments

    async def get_direct_messages(self, limit: int = 100) -> List[DirectMessage]:
        """获取私信列表"""
        response = await self._make_request(
            "GET",
            "/api/douyin/v1/message/list/",
            params={"count": limit},
        )
        data = response.json()

        messages: List[DirectMessage] = []
        for item in data.get("data", {}).get("messages", []):
            douyin_msg = DouyinMessage(**item)
            messages.append(DirectMessage(
                message_id=douyin_msg.msg_id,
                conversation_id=douyin_msg.conversation_id,
                sender_user_id=douyin_msg.sender_user_id,
                sender_name=douyin_msg.sender_nickname,
                content=douyin_msg.content,
                created_at=datetime.fromtimestamp(douyin_msg.create_time),
                is_from_user=douyin_msg.is_from_user,
            ))
        return messages

    async def get_user_info(self, user_id: str) -> Optional[UserInfo]:
        """获取用户信息"""
        try:
            response = await self._make_request(
                "GET",
                "/api/douyin/v1/user/info/",
                params={"user_id": user_id},
            )
            data = response.json()
            douyin_user = DouyinUserInfo(**data.get("data", {}))
            return UserInfo(
                user_id=douyin_user.user_id,
                nickname=douyin_user.nickname,
                avatar_url=douyin_user.avatar_url,
                follower_count=douyin_user.follower_count,
                following_count=douyin_user.following_count,
                description=douyin_user.description,
            )
        except PlatformAPIError:
            return None

    async def get_stats(self) -> PlatformStats:
        """获取账号统计"""
        response = await self._make_request(
            "GET",
            "/api/douyin/v1/user/stats/",
        )
        data = response.json()
        douyin_stats = DouyinStats(**data.get("data", {}))

        return PlatformStats(
            total_followers=douyin_stats.follower_count,
            total_likes=douyin_stats.total_liked,
            total_views=douyin_stats.total_viewed,
            total_posts=douyin_stats.total_posted,
            total_comments=0,  # API doesn't provide directly
            last_updated=datetime.utcnow(),
        )

    async def reply_comment(self, comment_id: str, content: str) -> bool:
        """回复评论"""
        try:
            response = await self._make_request(
                "POST",
                "/api/douyin/v1/comment/reply/",
                json={"comment_id": comment_id, "content": content},
            )
            data = response.json()
            return data.get("error_code", -1) == 0
        except PlatformAPIError:
            return False

    async def send_direct_message(self, user_id: str, content: str) -> bool:
        """发送私信"""
        try:
            response = await self._make_request(
                "POST",
                "/api/douyin/v1/message/send/",
                json={"user_id": user_id, "content": content},
            )
            data = response.json()
            return data.get("error_code", -1) == 0
        except PlatformAPIError:
            return False

    async def close(self):
        """关闭 HTTP 客户端连接"""
        await self._client.aclose()