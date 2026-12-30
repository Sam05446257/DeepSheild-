import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DeepShield API"
    environment: str = "development"
    database_url: str = "sqlite:///./data/deepshield.db"
    uploads_dir: str = "./data/uploads"
    max_upload_mb: int = 50
    cors_origins: str = "http://localhost:5173"
    ai_image_model_id: str = ""
    ai_confidence_threshold: float = 0.65
    deepfake_model_id: str = ""
    reverse_search_provider: str = "none"
    bing_visual_search_key: str = ""
    reverse_search_demo_mode: bool = True
    auth_enabled: bool = False
    jwt_secret: str = "change-this-development-secret"
    jwt_expiry_minutes: int = 480

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
DATA_DIR = Path(settings.uploads_dir)
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.joinpath(".gitkeep").touch(exist_ok=True)
