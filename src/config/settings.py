from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # -- App
    PROJECT_NAME: str = "FarmGuard KH API"
    VERSION: str = "0.3.0"
    ENVIRONMENT: str = "development"
    TIMEZONE: str = "Asia/Phnom_Penh"

    # -- MongoDB (same pattern as nextgen-api)
    MONGO_URI: str = ""
    MONGO_USERNAME: str = ""
    MONGO_PASSWORD: str = ""
    MONGO_HOST: str = "localhost"
    MONGO_PORT: str = "27017"
    MONGO_DATABASE: str = "farmguard"
    MONGO_TLS: str = ""

    # -- Auth (admin panel)
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""

    # -- HTTP
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173,http://localhost"

    # -- Risk engine
    CACHE_TTL_SECONDS: float = 1800

    # -- AI chat (Anthropic API) - optional
    ANTHROPIC_API_KEY: str = ""
    CHAT_MODEL: str = "claude-sonnet-5-5"

    # -- Telegram bot - optional
    TELEGRAM_BOT_TOKEN: str = ""

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
