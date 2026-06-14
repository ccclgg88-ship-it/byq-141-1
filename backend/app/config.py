from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "Master & Succubus IM API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    DATABASE_URL: str = "postgresql://postgres:postgres@db:5432/succubus_im"
    TEST_DATABASE_URL: str = "sqlite:///./test.db"

    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    MAX_MESSAGES_PER_SESSION: int = 5000
    CSV_EXPORT_MAX_ROWS: int = 10000

    SENSITIVE_WORDS: list = ["脏话", "违禁词", "违法", "违规"]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
