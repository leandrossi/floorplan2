from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    api_host: str = Field(default="127.0.0.1", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    database_url: str = Field(
        default="postgresql+psycopg://floorplan:floorplan@localhost:5432/floorplan",
        alias="DATABASE_URL",
    )
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="CORS_ORIGINS",
    )
    local_storage_root: str = Field(
        default="storage",
        alias="LOCAL_STORAGE_ROOT",
    )
    app_workspaces_root: str | None = Field(default=None, alias="APP_WORKSPACES_ROOT")
    pipeline_version: str = Field(default="mvp", alias="PIPELINE_VERSION")
    planner_version: str = Field(default="mvp", alias="PLANNER_VERSION")
    default_currency: str = Field(default="EUR", alias="DEFAULT_CURRENCY")
    kit_price_snapshot_ttl_hours: int = Field(default=24, alias="KIT_PRICE_SNAPSHOT_TTL_HOURS")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
