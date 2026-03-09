"""Parsing helpers for REPL slash commands."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass


@dataclass(frozen=True)
class ReplCommand:
    """A parsed command entered in chat REPL."""

    name: str
    args: list[str]


@dataclass(frozen=True)
class SaveCommandOptions:
    """Structured options for `/save` command behavior."""

    update: bool
    filename: str | None


def parse_repl_command(user_input: str) -> ReplCommand | None:
    """Parse `/command args` input into a structured command."""
    stripped = user_input.strip()
    if not stripped.startswith("/"):
        return None

    try:
        tokens = shlex.split(stripped)
    except ValueError:
        return ReplCommand(name="invalid", args=[])

    if not tokens:
        return ReplCommand(name="invalid", args=[])

    head = tokens[0]
    if head == "/":
        return ReplCommand(name="invalid", args=[])

    return ReplCommand(name=head[1:].lower(), args=tokens[1:])


def parse_save_command(args: list[str]) -> SaveCommandOptions:
    """Parse `/save` arguments for create vs. update behavior."""
    if not args:
        return SaveCommandOptions(update=False, filename=None)

    first = args[0].strip()
    if not first:
        return SaveCommandOptions(update=False, filename=None)

    if first == "--update":
        if len(args) == 1:
            return SaveCommandOptions(update=True, filename=None)
        if len(args) == 2:
            return SaveCommandOptions(update=True, filename=_normalize_save_name(args[1]))
        raise ValueError("Usage: /save [--name] | /save --update [filename]")

    if first.startswith("--update="):
        if len(args) != 1:
            raise ValueError("Usage: /save [--name] | /save --update [filename]")
        value = first.split("=", maxsplit=1)[1].strip()
        if not value:
            return SaveCommandOptions(update=True, filename=None)
        return SaveCommandOptions(update=True, filename=sanitize_filename(value))

    if len(args) > 1:
        raise ValueError("Usage: /save [--name] | /save --update [filename]")

    return SaveCommandOptions(update=False, filename=_normalize_save_name(first))


def _normalize_save_name(candidate: str) -> str:
    """Normalize a filename token used in `/save` commands."""
    value = candidate.strip()
    if value.startswith("--") and len(value) > 2:
        value = value[2:]
    return sanitize_filename(value)


def sanitize_filename(raw_name: str) -> str:
    """Normalize a chat filename and enforce `.md` extension."""
    normalized = raw_name.strip().replace(" ", "_")
    normalized = re.sub(r"[^A-Za-z0-9._-]", "", normalized)
    normalized = normalized.strip("._-")

    if not normalized:
        raise ValueError("Filename is empty after sanitization.")

    if not normalized.endswith(".md"):
        normalized = f"{normalized}.md"

    return normalized
