"""Configuración de la plataforma CL Circular."""
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuración de la aplicación."""
    app_name: str = "CL Circular Predictive Analytics"
    data_upload_dir: Path = Path("data/uploads")
    max_upload_mb: int = 50
    # Corredores logísticos
    corridors: list[str] = ["Mexico", "Texas", "Florida"]
    sectors: list[str] = ["frutas", "verduras", "flores"]

    class Config:
        env_file = ".env"


settings = Settings()
settings.data_upload_dir.mkdir(parents=True, exist_ok=True)
