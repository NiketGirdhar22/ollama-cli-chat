"""Conversation persistence for markdown chat history files."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from config import ensure_chats_dir
from command_parser import sanitize_filename


class ChatHistoryManager:
    """Read/write markdown transcripts for chat conversations."""

    def __init__(self, chats_dir: Path) -> None:
        """Initialize manager and ensure storage directory exists."""
        self.chats_dir = chats_dir
        ensure_chats_dir(self.chats_dir)

    def list_histories(self) -> list[Path]:
        """Return available chat history files ordered by name."""
        ensure_chats_dir(self.chats_dir)
        return sorted(self.chats_dir.glob("*.md"))

    def save_history(
        self,
        messages: list[dict[str, str]],
        filename: str | None = None,
    ) -> Path:
        """Save messages as markdown and return output path."""
        ensure_chats_dir(self.chats_dir)
        name = sanitize_filename(filename) if filename else self._timestamp_filename()
        target = self.chats_dir / name

        lines: list[str] = []
        for message in messages:
            role = message.get("role", "")
            content = message.get("content", "")

            if role == "user":
                heading = "## User"
            elif role == "assistant":
                heading = "## Assistant"
            else:
                continue

            lines.extend([heading, "", content.strip(), "", "---", ""])

        target.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        return target

    def load_history(self, filename: str) -> list[dict[str, str]]:
        """Load markdown transcript and return message dictionaries."""
        safe_name = sanitize_filename(filename)
        target = self.chats_dir / safe_name
        if not target.exists():
            raise FileNotFoundError(f"Chat file not found: {safe_name}")

        text = target.read_text(encoding="utf-8")
        return self._parse_markdown_history(text)

    @staticmethod
    def _timestamp_filename() -> str:
        """Generate default timestamped chat filename."""
        stamp = datetime.now().strftime("chat_%Y-%m-%d_%H-%M.md")
        return stamp

    @staticmethod
    def _parse_markdown_history(text: str) -> list[dict[str, str]]:
        """Parse markdown chat sections into Ollama chat message format."""
        messages: list[dict[str, str]] = []
        current_role: str | None = None
        buffer: list[str] = []

        def flush_buffer() -> None:
            """Append parsed role/content section into messages list."""
            nonlocal current_role, buffer
            if current_role is None:
                buffer = []
                return

            content = "\n".join(buffer).strip()
            messages.append({"role": current_role, "content": content})
            buffer = []

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if line == "## User":
                flush_buffer()
                current_role = "user"
                continue
            if line == "## Assistant":
                flush_buffer()
                current_role = "assistant"
                continue
            if line == "---":
                flush_buffer()
                current_role = None
                continue

            if current_role is not None:
                buffer.append(raw_line)

        flush_buffer()
        return [msg for msg in messages if msg.get("content")]
