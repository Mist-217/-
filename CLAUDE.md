# SocialClaw - Platform Data Acquisition Module

> This module enables agents to acquire and synchronize data from social media platforms through a generic adapter interface.

## Overview

The **Platform Data Acquisition** module provides:
- **Generic adapter pattern**: Add new platforms by implementing a simple abstract base class
- **Mixed authentication**: Supports both OAuth 2.0 (with automatic refresh) and direct token configuration
- **Encrypted token storage**: All tokens are encrypted at rest using Fernet encryption
- **Full and incremental synchronization**: Sync all data or just updates since last sync
- **Async I/O**: All API calls are asynchronous with proper rate limiting
- **Background task support**: Long sync operations run in the background
- **REST API**: Full HTTP API for managing connections and querying data

## Architecture

```
app/
├── platforms/                    # Platform client module
│   ├── __init__.py              # Module exports
│   ├── types.py                 # Common dataclass types
│   ├── errors.py                # Exception hierarchy
│   ├── base.py                  # BasePlatformClient ABC
│   ├── registry.py              # Platform registry (singleton)
│   └── douyin/                  # Douyin implementation
│       ├── __init__.py          # Auto-registers DouyinClient
│       ├── schemas.py           # Douyin API response schemas
│       └── client.py            # Douyin client implementation
├── models/
│   └── platform_data.py         # SQLAlchemy database models
├── schemas/
│   └── platform_data.py         # Pydantic request/response schemas
├── services/
│   └── platform_data_service.py # Business logic service
├── api/v1/
│   └── platform_data.py         # REST API endpoints
└── core/
    └── security.py              # Encryption utilities
```

## For Agents: How to Use

### 1. Add a new platform

To add support for a new platform:

1. **Create directory**: `app/platforms/{platform_name}/`
2. **Create `__init__.py`**:
   ```python
   from .client import {PlatformName}Client
   from app.platforms import registry
   registry.register("{platform_name}", {PlatformName}Client)
   __all__ = ["{PlatformName}Client"]
   ```

3. **Create `schemas.py`**: Define Pydantic models for the platform's API responses
4. **Create `client.py`**: Implement `{PlatformName}Client(BasePlatformClient)` with all abstract methods

Required methods:
```python
from app.platforms.base import BasePlatformClient

class MyPlatformClient(BasePlatformClient):

    @property
    def platform_name(self) -> str: ...

    async def authenticate(self) -> PlatformAuth: ...
    async def refresh_token(self) -> PlatformAuth: ...
    async def get_posts(self, limit: int = 50, offset: int = 0) -> List[Post]: ...
    async def get_post_comments(self, post_id: str, limit: int = 100) -> List[Comment]: ...
    async def get_direct_messages(self, limit: int = 100) -> List[DirectMessage]: ...
    async def get_user_info(self) -> UserInfo: ...
    async def get_stats(self) -> PlatformStats: ...
    async def reply_comment(self, comment_id: str, content: str) -> dict: ...
    async def send_direct_message(self, receiver_id: str, content: str) -> dict: ...
    async def close(self) -> None: ...
```

### 2. API Endpoints

All endpoints require JWT authentication (via `Authorization: Bearer <token>`).

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/platform-data/connections` | Create platform connection |
| GET | `/api/v1/platform-data/connections` | List user's connections |
| DELETE | `/api/v1/platform-data/connections/{connection_id}` | Delete connection |
| POST | `/api/v1/platform-data/sync/{connection_id}` | Trigger sync (background) |
| GET | `/api/v1/platform-data/sync/{sync_id}` | Get sync status |
| GET | `/api/v1/platform-data/posts/{connection_id}` | List synced posts |
| GET | `/api/v1/platform-data/comments/{post_id}` | List post comments |
| GET | `/api/v1/platform-data/messages/{connection_id}` | List synced messages |
| POST | `/api/v1/platform-data/comments/{comment_id}/reply` | Reply to a comment |
| POST | `/api/v1/platform-data/messages/{user_id}` | Send direct message |
| GET | `/api/v1/platform-data/platforms` | List registered platforms |

### 3. Usage Example (Python)

```python
from app.services.platform_data_service import PlatformDataService
from app.schemas.platform_data import PlatformConnectionCreate
from sqlalchemy.ext.asyncio import AsyncSession

# Create a connection
service = PlatformDataService(db_session)
connection = await service.create_connection(
    user_id="user-123",
    connection_in=PlatformConnectionCreate(
        platform_name="douyin",
        auth_type="oauth",
        access_token="user-access-token",
        refresh_token="user-refresh-token",
        expires_at=datetime(2025, 1, 1),
    )
)

# Get client for the connection
client = service.get_client_for_connection(connection)

# Fetch posts
posts = await client.get_posts(limit=50)

# Run full sync
result = await service.run_sync(
    sync_id="sync-123",
    connection_id=connection.connection_id,
    sync_type="full",
)
```

## Design Decisions

### Why generic ABC + registry?
- Makes it easy for agents to add new platforms
- All platform clients implement the same interface
- The service layer doesn't need to know platform-specific details

### Why encrypted token storage?
- Tokens have full access to the user's social media account
- We never store them in plaintext in the database
- Encryption key is configured via environment variable

### Why async I/O?
- Platform API calls are network-bound
- Async allows better throughput for multiple concurrent sync operations
- Uses httpx.AsyncClient for all HTTP requests

### Why background sync?
- Syncing large amounts of data can take time
- API returns immediately with sync_id
- Client polls GET `/sync/{sync_id}` for status updates

## Database Models

- **platform_connections**: Encrypted platform connection configuration
- **acquired_posts**: Synchronized posts
- **acquired_comments**: Synchronized comments
- **acquired_messages**: Synchronized direct messages
- **sync_history**: Sync operation history with status tracking

## Environment Configuration

Add these to your `.env`:
```
DATA_ENCRYPTION_KEY=your-base64-32byte-key-here
```

Generate a new key with:
```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

## Adding a New Platform - Checklist

- [ ] Create platform directory `app/platforms/{name}/`
- [ ] Create `__init__.py` that registers client with registry
- [ ] Create `schemas.py` with Pydantic models for API responses
- [ ] Create `client.py` implementing all abstract methods from `BasePlatformClient`
- [ ] Test: rate limiting (429) with Retry-After works
- [ ] Test: token refresh on 401 works
- [ ] Test: all methods convert to common types correctly
- [ ] Verify: exceptions are from `app.platforms.errors`

## Current Supported Platforms

- **douyin**: TikTok/Douyin Open API

## Agent Instructions

When working with this module:
1. Follow the existing patterns - ABC for clients, dataclasses for common types, Pydantic for API schemas, SQLAlchemy for models
2. Keep encryption working - never log or expose raw tokens
3. Always handle 429 rate limiting properly - respect the Retry-After header
4. Use the tenacity retry decorator for automatic retries
5. Keep the separation of concerns: client handles API communication, service handles business logic, API handles HTTP
