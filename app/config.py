from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/payment_db"
    api_key: str = "local-development-key"
    gateway_webhook_secret: str = "local-webhook-secret"
    redis_url: str = "redis://localhost:6379/0"
    app_env: str = "development"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
