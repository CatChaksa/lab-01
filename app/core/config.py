from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Насіннєва лабораторія"
    environment: str = "development"
    log_level: str = "INFO"

    secret_key: SecretStr
    database_url: SecretStr
    jwt_secret: SecretStr

    jwt_alg: str = "HS256"
    access_ttl_min: int = 15
    refresh_ttl_days: int = 30
    errors_base_uri: str = "https://seed-lab.local/errors"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="forbid",
    )


settings = Settings()