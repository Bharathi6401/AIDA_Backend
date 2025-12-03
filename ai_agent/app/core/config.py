from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Live DB Analytics AI Agent"
    app_version: str = "0.1.0"

    # OpenAI
    gai_api_key: str
    gai_model: str = "gpt-4.1"

    # Database
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "live_aida"
    db_user: str = "postgres"
    db_password: str = "root"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()


