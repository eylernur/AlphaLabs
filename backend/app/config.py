from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    gemini_api_key: str
    tavily_api_key: str
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_model: str = "gemini-2.5-flash"
    database_url: str = "sqlite+aiosqlite:///./data/ai_scientist.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    debug: bool = False
    synthesis_threshold: int = 3   # synthesize rules after N new corrections per type


settings = Settings()
