import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()

class Settings(BaseSettings):
    PROJECT_NAME: str = "Agregador Gamer API"
    
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/agregador_gamer")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    MEILISEARCH_URL: str = os.getenv("MEILISEARCH_URL", "http://localhost:7700")
    MEILISEARCH_KEY: str = os.getenv("MEILISEARCH_KEY", "MASTER_KEY_DESENVOLVIMENTO_123")
    
    @property
    def MEILI_URL(self) -> str:
        return self.MEILISEARCH_URL

    @property
    def MEILI_MASTER_KEY(self) -> str:
        return self.MEILISEARCH_KEY

    MERCADO_LIVRE_CLIENT_ID: str = ""
    MERCADO_LIVRE_CLIENT_SECRET: str = ""
    # ADICIONADO AQUI:
    MERCADO_LIVRE_ACCESS_TOKEN: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False
    )

settings = Settings()