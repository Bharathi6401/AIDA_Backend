from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "Genie Maintenance Chatbot"
    PDF_PATH: str = "data/genie_manual_50_pages.pdf"
    VECTOR_DB_PATH: str = "vectorstore/chroma_db"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    GROQ_API_KEY: str
    ALLOWED_ORIGINS: list = ["http://localhost:3000"]

    # Add to app/core/config.py
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    
    class Config:
        env_file = ".env"

settings = Settings()