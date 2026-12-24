"""Settings, read from the environment. The API key is not here: the SDK finds it by itself."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from assistant.prompts import PromptVersion


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ASSISTANT_")

    prompt_version: PromptVersion = "hardened"
    corpus: Path = Path("corpus")
    log: Path | None = None
    model: str = "claude-haiku-5-5"
    timeout_seconds: float = 20
