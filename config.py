"""Application configuration for ollama-cli-chat."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_API_BASE = f"{DEFAULT_OLLAMA_HOST}/api"
DEFAULT_TIMEOUT_SECONDS = 120
DEFAULT_CHATS_DIR = Path("chats")


@dataclass(frozen=True)
class AppConfig:
    """Runtime configuration values for the CLI."""

    ollama_host: str = DEFAULT_OLLAMA_HOST
    api_base: str = DEFAULT_API_BASE
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS
    chats_dir: Path = DEFAULT_CHATS_DIR


def ensure_chats_dir(chats_dir: Path) -> None:
    """Create the chats directory if it does not already exist."""
    chats_dir.mkdir(parents=True, exist_ok=True)
