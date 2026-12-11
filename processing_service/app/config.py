
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_ENV: str = "local"

    DATABASE_URL : str
    SERVICE_TOKEN: str
    REDIS_URL: str
    ARQ_MAX_JOBS: int = 10
    ARQ_JOB_TIMEOUT: int = 300

    model_config = SettingsConfigDict(
        env_file=".env"
    )

settings = Settings()