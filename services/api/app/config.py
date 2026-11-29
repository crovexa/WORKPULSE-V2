"""Application configuration loaded from environment variables.

All secrets (database URL, JWT secret, payment keys, Telegram token) live here
on the backend ONLY - never in frontend code or agent packages.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- app ---
    app_name: str = "WorkPulse API"
    environment: str = "development"
    debug: bool = True

    # --- database ---
    # Default = local SQLite (zero setup). Set DATABASE_URL to a TiDB/MySQL
    # URL in production, e.g.
    # mysql+pymysql://user:pass@host:4000/workpulse?ssl_verify_cert=false
    database_url: str = "sqlite:///./workpulse.db"

    # --- auth ---
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    mfa_issuer: str = "WorkPulse"

    # --- integrations (provided later by the owner) ---
    payment_provider: str = "stub"          # stub | razorpay | stripe | custom | workpulse
    payment_webhook_secret: str = ""
    telegram_bot_token: str = ""
    telegram_admin_ids: str = ""            # comma separated
    # shared secret the Telegram purchase bot sends (X-Bot-Token) to use the
    # customer register/search endpoints without a user login.
    bot_service_token: str = "change-me-bot-token"

    # --- WorkPulse Pay (our own self-hosted UPI gateway) ---
    gateway_base_url: str = "http://127.0.0.1:6200"
    gateway_api_key: str = "change-me-api-key"
    gateway_webhook_secret: str = "change-me-webhook-secret"

    # --- storage ---
    storage_backend: str = "local"          # local | r2
    storage_local_dir: str = "./storage"
    r2_account_id: str = ""
    r2_access_key: str = ""
    r2_secret_key: str = ""
    r2_bucket: str = ""

    # --- CORS ---
    cors_origins: str = "http://localhost:5173,https://workpulse-holder.crovexa26.workers.dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()