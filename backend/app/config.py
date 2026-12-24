import os
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    GEMINI_API_KEY: SecretStr = SecretStr("")
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    DOCUMIND_DATA: Path = Path(os.getenv("LOCALAPPDATA", Path.home())) / "DocuMind" / "index"
    LOCAL_AI_DIR: Path = Path("D:/iampr/PowerGuard/local-ai")
    LOCAL_MODEL: str = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
    PREFERRED_MODEL: Path = Path("D:/iampr/DocuMind-AI/models/qwen2.5-3b-instruct-q4_k_m.gguf")
    LOCAL_DEVICE: str = "Vulkan1"
    LOCAL_PORT: int = 18943

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
