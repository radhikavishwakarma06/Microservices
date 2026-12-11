from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_ENV: str = "local"

    PROCESSING_SERVICE_URL: str
    PROCESSING_TIMEOUT_SECONDS: int = 5

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    DATABASE_URL: str

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    SERVICE_TOKEN: str

    model_config = SettingsConfigDict(
        env_file=".env"
    )


settings = Settings()