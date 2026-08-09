from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_API_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = Path(__file__).resolve().parents[3]


class RuntimeConfigError(RuntimeError):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT / ".env", _API_ROOT / ".env", ".env"),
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
    storage_provider: str = Field(default="local", alias="STORAGE_PROVIDER")
    s3_endpoint_url: str | None = Field(default=None, alias="S3_ENDPOINT_URL")
    s3_region: str = Field(default="us-east-1", alias="S3_REGION")
    s3_bucket: str | None = Field(default=None, alias="S3_BUCKET")
    s3_access_key_id: str | None = Field(default=None, alias="S3_ACCESS_KEY_ID")
    s3_secret_access_key: str | None = Field(default=None, alias="S3_SECRET_ACCESS_KEY")
    s3_force_path_style: bool = Field(default=True, alias="S3_FORCE_PATH_STYLE")
    artifact_access_secret: str = Field(default="dev-artifact-secret", alias="ARTIFACT_ACCESS_SECRET")
    app_workspaces_root: str | None = Field(default=None, alias="APP_WORKSPACES_ROOT")
    pipeline_version: str = Field(default="mvp", alias="PIPELINE_VERSION")
    planner_version: str = Field(default="mvp", alias="PLANNER_VERSION")
    planner_execution_mode: str = Field(default="sync", alias="PLANNER_EXECUTION_MODE")
    default_currency: str = Field(default="EUR", alias="DEFAULT_CURRENCY")
    kit_price_snapshot_ttl_hours: int = Field(default=24, alias="KIT_PRICE_SNAPSHOT_TTL_HOURS")
    payment_provider: str = Field(default="manual", alias="PAYMENT_PROVIDER")
    payment_webhook_secret: str = Field(default="manual-test-secret", alias="PAYMENT_WEBHOOK_SECRET")
    stripe_secret_key: str | None = Field(default=None, alias="STRIPE_SECRET_KEY")
    stripe_webhook_secret: str | None = Field(default=None, alias="STRIPE_WEBHOOK_SECRET")
    payment_success_url: str = Field(default="http://localhost:3000/checkout/success", alias="PAYMENT_SUCCESS_URL")
    payment_cancel_url: str = Field(default="http://localhost:3000/checkout/cancel", alias="PAYMENT_CANCEL_URL")
    email_provider: str = Field(default="logging", alias="EMAIL_PROVIDER")
    email_from_address: str = Field(default="orders@example.test", alias="EMAIL_FROM_ADDRESS")
    email_reply_to: str | None = Field(default=None, alias="EMAIL_REPLY_TO")
    logging_email_fail_sends: bool = Field(default=False, alias="LOGGING_EMAIL_FAIL_SENDS")
    smtp_host: str | None = Field(default=None, alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str | None = Field(default=None, alias="SMTP_USERNAME")
    smtp_password: str | None = Field(default=None, alias="SMTP_PASSWORD")
    smtp_use_tls: bool = Field(default=True, alias="SMTP_USE_TLS")
    admin_api_token: str = Field(default="dev-admin-token", alias="ADMIN_API_TOKEN")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    request_id_header: str = Field(default="X-Request-ID", alias="REQUEST_ID_HEADER")
    max_upload_mb: int = Field(default=20, alias="MAX_UPLOAD_MB")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    assistant_model: str = Field(default="gpt-4o-mini", alias="ASSISTANT_MODEL")
    assistant_enabled: bool = Field(default=True, alias="ASSISTANT_ENABLED")
    assistant_rate_limit_per_hour: int = Field(default=20, alias="ASSISTANT_RATE_LIMIT_PER_HOUR")
    assistant_config_cache_seconds: int = Field(default=60, alias="ASSISTANT_CONFIG_CACHE_SECONDS")
    floorplan_gen_candidate_ttl_hours: int = Field(default=24, alias="FLOORPLAN_GEN_CANDIDATE_TTL_HOURS")
    cubicasa_data_root: Path = Field(
        default=Path(".data/cubicasa5k/cubicasa5k"),
        alias="CUBICASA_DATA_ROOT",
    )
    cubicasa_search_limit: int = Field(default=10, alias="CUBICASA_SEARCH_LIMIT")

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def resolved_cubicasa_data_root(self) -> Path:
        root = Path(self.cubicasa_data_root)
        if not root.is_absolute():
            root = _REPO_ROOT / root
        return root.resolve()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def normalized_app_env(self) -> str:
        return self.app_env.lower().strip()

    @property
    def is_production_like(self) -> bool:
        return self.normalized_app_env in {"staging", "production"}

    def validate_runtime(self) -> None:
        errors: list[str] = []
        if self.storage_provider not in {"local", "s3"}:
            errors.append("STORAGE_PROVIDER must be local or s3.")
        if self.payment_provider not in {"manual", "stripe"}:
            errors.append("PAYMENT_PROVIDER must be manual or stripe.")
        if self.email_provider not in {"logging", "smtp"}:
            errors.append("EMAIL_PROVIDER must be logging or smtp.")
        if self.planner_execution_mode != "sync":
            errors.append("Only PLANNER_EXECUTION_MODE=sync is implemented for the pilot.")

        if self.storage_provider == "s3":
            required = {
                "S3_BUCKET": self.s3_bucket,
                "S3_ACCESS_KEY_ID": self.s3_access_key_id,
                "S3_SECRET_ACCESS_KEY": self.s3_secret_access_key,
            }
            errors.extend(f"{name} is required for S3 storage." for name, value in required.items() if not value)
        if self.payment_provider == "stripe":
            required = {
                "STRIPE_SECRET_KEY": self.stripe_secret_key,
                "STRIPE_WEBHOOK_SECRET": self.stripe_webhook_secret,
            }
            errors.extend(f"{name} is required for Stripe payments." for name, value in required.items() if not value)
        if self.email_provider == "smtp":
            required = {
                "SMTP_HOST": self.smtp_host,
                "SMTP_USERNAME": self.smtp_username,
                "SMTP_PASSWORD": self.smtp_password,
            }
            errors.extend(f"{name} is required for SMTP email." for name, value in required.items() if not value)

        if self.is_production_like:
            if self.storage_provider == "local":
                errors.append("Production-like environments must use STORAGE_PROVIDER=s3.")
            if self.payment_provider == "manual":
                errors.append("Production-like environments must use a real payment provider.")
            if self.email_provider == "logging":
                errors.append("Production-like environments must use a real email provider.")
            if self.admin_api_token == "dev-admin-token" or len(self.admin_api_token) < 32:
                errors.append("ADMIN_API_TOKEN must be changed to a high-entropy value.")
            if self.artifact_access_secret == "dev-artifact-secret" or len(self.artifact_access_secret) < 32:
                errors.append("ARTIFACT_ACCESS_SECRET must be changed to a high-entropy value.")

        if errors:
            raise RuntimeConfigError(" ".join(errors))


@lru_cache
def get_settings() -> Settings:
    return Settings()
