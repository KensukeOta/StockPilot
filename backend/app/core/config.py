from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="forbid",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_runtime: Literal["local", "compose"] = "local"
    app_origin: str = "http://localhost:3000"
    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    rate_limit_hmac_key: SecretStr | None = None
    model_manifest_path: str | None = None
    demo_mode: bool = False

    @field_validator("app_origin")
    @classmethod
    def validate_origin(cls, value: str) -> str:
        try:
            parts = urlsplit(value)
            port = parts.port
        except ValueError:
            raise ValueError("Invalid application origin") from None
        if (
            parts.scheme not in {"http", "https"}
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.path
            or parts.query
            or parts.fragment
            or any(c.isspace() for c in value)
            or port == 0
            or value != f"{parts.scheme}://{parts.netloc}"
        ):
            raise ValueError("Invalid application origin")
        return value

    @model_validator(mode="after")
    def validate_foundation_environment(self) -> "Settings":
        if self.app_env == "production" or self.demo_mode:
            raise ValueError("Public deployment is not supported in Phase 3-C")
        if self.app_runtime == "compose" and self.app_env != "development":
            raise ValueError("Compose supports development only")
        return self
