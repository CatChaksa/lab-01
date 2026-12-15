from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Насіннєва лабораторія"
    environment: str = "development"
    secret_key: str
    database_url: str
    jwt_secret: str

    jwt_alg: str = "HS256"
    access_ttl_min: int = 15
    refresh_ttl_days: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    errors_base_uri: str = "https://seed-lab.local/errors"


settings = Settings()