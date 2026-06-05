from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_env: str = "development"
    app_secret_key: str = "change-me-in-production"
    app_debug: bool = False
    app_name: str = "GridPulse"
    app_version: str = "0.1.0"

    # Database
    database_url: str = "postgresql+asyncpg://gridpulse:gridpulse_secret@localhost:5432/gridpulse"
    db_pool_size: int = 20
    db_max_overflow: int = 40

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # MQTT
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str = "gridpulse"
    mqtt_password: str = "mqtt_secret"
    mqtt_client_id: str = "gridpulse-backend"

    # LLM
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""

    # Energy market
    spot_price_baseline_eur_kwh: float = 0.12
    auction_interval_seconds: float = 1.0
    max_auction_price_eur_kwh: float = 0.50
    min_auction_price_eur_kwh: float = 0.01

    # Agent concurrency
    max_prosumer_agents: int = 1000
    max_consumer_agents: int = 1000
    max_storage_agents: int = 500
    max_stabilizer_agents: int = 100

    # Metrics
    metrics_enabled: bool = True
    metrics_port: int = 9090

    @field_validator("app_env")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"app_env must be one of {allowed}")
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
