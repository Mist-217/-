"""Minimal configuration for testing"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Generate a new key with: from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())
    DATA_ENCRYPTION_KEY: str = "Vmej6UPZrsfA-h80x4KbPmUL8aPbG6n3kOYcM7vZfKA="

    # Other required settings for the base project
    DATABASE_URL: str = "sqlite+aiosqlite:///./test.db"
    SECRET_KEY: str = "test-secret-key"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30


settings = Settings()
