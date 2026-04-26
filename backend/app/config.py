from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # --- Search ---
    tavily_api_key: str

    # --- LLM provider keys (set the one matching LLM_MODEL) ---
    gemini_api_key: str = ""
    anthropic_api_key: str = ""

    # --- Model selection ---
    # Use LiteLLM provider-prefix format:
    #   Gemini:  gemini/gemini-2.5-flash
    #   Claude:  anthropic/claude-sonnet-4-5
    # Changing this one line switches the entire app to a different model.
    llm_model: str = "gemini/gemini-2.5-flash"

    # --- Database ---
    database_url: str = "sqlite+aiosqlite:///./data/ai_scientist.db"

    # --- Server ---
    cors_origins: list[str] = ["http://localhost:5173"]
    debug: bool = False

    # --- Learning loop ---
    synthesis_threshold: int = 3   # synthesize rules after N new corrections per type


settings = Settings()
