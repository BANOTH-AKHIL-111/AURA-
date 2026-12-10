import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, SecretStr


class Settings(BaseModel):
    database_url: SecretStr = SecretStr("")
    supabase_url: str = ""
    supabase_publishable_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    embedding_model: str = ""
    embedding_dimensions: int = 768
    retrieval_top_k: int = 5
    similarity_threshold: float = 0.85
    kb_version: str = "aura-v1"
    approved_comparison_groups: str = ""
    app_env: str = "development"
    local_dashboard: bool = False
    log_level: str = "INFO"
    frontend_dir: Path = Path("frontend/dist")

    @property
    def embedding_config(self) -> str:
        return f"{self.embedding_model}:{self.embedding_dimensions}:intake-v1"


def load_settings() -> Settings:
    values = {**dotenv_values(Path(".env")), **os.environ}
    settings = Settings.model_validate(
        {key: values[key.upper()] for key in Settings.model_fields if values.get(key.upper())}
    )
    if (settings.embedding_dimensions, settings.retrieval_top_k, settings.similarity_threshold) != (768, 5, 0.85):
        raise ValueError("The current schema requires dimensions=768, Top-5 and threshold=0.85")
    return settings
