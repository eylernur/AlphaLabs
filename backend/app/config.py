from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    anthropic_api_key: str
    database_url: str = "sqlite+aiosqlite:///./data/ai_scientist.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    debug: bool = False
    synthesis_threshold: int = 3   # synthesize rules after N new corrections per type


settings = Settings()
