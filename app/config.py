"""Application configuration loaded exclusively from environment variables."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for Axon Sales Analytics service."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Axon Sales Analytics"
    app_version: str = "0.1.0"
    app_env: str = Field(default="staging", pattern="^(local|staging|production|test)$")
    app_port: int = Field(default=8000, ge=1, le=65535)
    rate_limit_per_minute: int = Field(default=120, ge=0, le=100000)

    mysql_host: str = "db"
    mysql_port: int = Field(default=3306, ge=1, le=65535)
    mysql_database: str = "classicmodels"
    mysql_user: str = "axon_reader"
    mysql_password: str = ""
    mysql_connect_timeout: int = Field(default=5, ge=1, le=30)


def get_settings() -> Settings:
    """Return current application settings."""
    return Settings()
