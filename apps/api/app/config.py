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
    payment_provider: str = Field(default="manual", alias="PAYMENT_PROVIDER")
    payment_webhook_secret: str = Field(default="manual-test-secret", alias="PAYMENT_WEBHOOK_SECRET")
    payment_success_url: str = Field(default="http://localhost:3000/checkout/success", alias="PAYMENT_SUCCESS_URL")
    payment_cancel_url: str = Field(default="http://localhost:3000/checkout/cancel", alias="PAYMENT_CANCEL_URL")
    email_provider: str = Field(default="logging", alias="EMAIL_PROVIDER")
    email_from_address: str = Field(default="orders@example.test", alias="EMAIL_FROM_ADDRESS")
    email_reply_to: str | None = Field(default=None, alias="EMAIL_REPLY_TO")
    logging_email_fail_sends: bool = Field(default=False, alias="LOGGING_EMAIL_FAIL_SENDS")
    admin_api_token: str = Field(default="dev-admin-token", alias="ADMIN_API_TOKEN")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
