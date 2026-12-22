
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.matching.config import MatchingConfig


class Settings(BaseSettings):
    bedrock_model_id: str = ""
    bedrock_region: str = ""
    matching: MatchingConfig = MatchingConfig()
    app_name: str = "FoodResQ API"
    app_version: str = "1.0.0"
    environment: str = "development"
    database_url: str = "sqlite:///./foodresq.db"

    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_nested_delimiter="__",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
