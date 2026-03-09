"""Command-line interface and chat REPL for ollama-cli-chat."""

from __future__ import annotations

import argparse
from pathlib import Path

from rich.console import Console
from rich.prompt import Prompt

from chat_history import ChatHistoryManager
from command_parser import (
    ReplCommand,
    parse_repl_command,
    parse_save_command,
    sanitize_filename,
)
from config import AppConfig
from model_manager import ModelManager
from ollama_api import OllamaAPIError, OllamaClient


def build_parser() -> argparse.ArgumentParser:
    """Create and configure the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="ollama-chat",
        description="Chat with local Ollama models from your terminal.",
    )
    parser.add_argument("--chat", action="store_true", help="start interactive chat")
    parser.add_argument("--model", type=str, help="specify model to use")
    parser.add_argument("--list-models", action="store_true", help="list installed models")
    parser.add_argument("--pull", type=str, metavar="MODEL", help="download a model")
    parser.add_argument("--history", action="store_true", help="list saved chats")
    parser.add_argument("--resume", type=str, metavar="FILE", help="resume a saved chat")
    return parser


class OllamaCLI:
    """Top-level coordinator for all CLI operations."""

    def __init__(self, config: AppConfig | None = None) -> None:
        """Initialize API clients and helper managers."""
        self.config = config or AppConfig()
        self.console = Console()
        self.client = OllamaClient(
            base_url=self.config.api_base,
            timeout_seconds=self.config.timeout_seconds,
        )
        self.model_manager = ModelManager(self.client, self.console)
        self.history_manager = ChatHistoryManager(self.config.chats_dir)
        self._active_chat_file: str | None = None

    def run(self, argv: list[str] | None = None) -> int:
        """Run CLI command based on parsed arguments."""
        parser = build_parser()
        args = parser.parse_args(argv)

        performed_action = False

        if args.list_models:
            self.model_manager.print_models()
            performed_action = True

        if args.pull:
            self.model_manager.pull_model_interactive(args.pull)
            performed_action = True

        if args.history:
            self._print_saved_histories()
            performed_action = True

        should_chat = args.chat or bool(args.resume)
        if should_chat:
            self.start_chat(model_name=args.model, resume_file=args.resume)
            performed_action = True

        if not performed_action:
            parser.print_help()

        return 0

    def start_chat(self, model_name: str | None = None, resume_file: str | None = None) -> None:
        """Start interactive chat loop with optional loaded history."""
        messages: list[dict[str, str]] = []
        self._active_chat_file = None

        if resume_file:
            try:
                messages = self.history_manager.load_history(resume_file)
                self._active_chat_file = sanitize_filename(resume_file)
                self.console.print(f"[green]Loaded chat:[/green] {self._active_chat_file}")
            except (FileNotFoundError, ValueError) as exc:
                self.console.print(f"[red]{exc}[/red]")
                return

        selected_model = model_name or self._choose_model()
        if not selected_model:
            return

        self.console.print(f"[bold cyan]🤖 Using model:[/bold cyan] {selected_model}")
        if messages:
            self._print_conversation(messages)
        self.console.print("Type /help for commands.")

        while True:
            try:
                user_input = Prompt.ask("[bold green]You[/bold green]")
            except (KeyboardInterrupt, EOFError):
                self.console.print("\n[cyan]Goodbye.[/cyan]")
                return

            if not user_input.strip():
                continue

            command = parse_repl_command(user_input)
            if command is not None:
                should_continue = self._handle_repl_command(command, messages, selected_model)
                if not should_continue:
                    self.console.print("[cyan]Goodbye.[/cyan]")
                    return
                if command.name == "model" and command.args:
                    selected_model = command.args[0]
                continue

            messages.append({"role": "user", "content": user_input})
            self.console.print("[bold magenta]AI:[/bold magenta] ", end="")

            assistant_reply_chunks: list[str] = []
            try:
                for token in self.client.chat_stream(selected_model, messages):
                    assistant_reply_chunks.append(token)
                    self.console.print(token, end="", style="white")
                self.console.print()
            except OllamaAPIError as exc:
                if messages and messages[-1].get("role") == "user":
                    messages.pop()
                self.console.print(f"\n[red]{exc}[/red]")
                continue

            assistant_reply = "".join(assistant_reply_chunks).strip()
            if assistant_reply:
                messages.append({"role": "assistant", "content": assistant_reply})

    def _choose_model(self) -> str | None:
        """Select a model interactively when one is not provided."""
        try:
            return self.model_manager.choose_model_interactive()
        except OllamaAPIError as exc:
            self.console.print(f"[red]{exc}[/red]")
            return None

    def _handle_repl_command(
        self,
        command: ReplCommand,
        messages: list[dict[str, str]],
        current_model: str,
    ) -> bool:
        """Handle slash commands. Return False to exit chat."""
        if command.name == "help":
            self._print_repl_help()
            return True

        if command.name == "bye":
            return False

        if command.name == "save":
            try:
                save_options = parse_save_command(command.args)
                target_name: str | None = None

                if save_options.update:
                    target_name = save_options.filename or self._active_chat_file
                    if not target_name:
                        self.console.print(
                            "[red]No active chat file. Use /save --name first or run /save --update <filename>.[/red]"
                        )
                        return True

                output = self.history_manager.save_history(messages, target_name or save_options.filename)
                self._active_chat_file = output.name
                if save_options.update:
                    self.console.print(f"[green]Chat updated:[/green] {output}")
                else:
                    self.console.print(f"[green]Chat saved to[/green] {output}")
            except ValueError as exc:
                self.console.print(f"[red]{exc}[/red]")
            return True

        if command.name == "history":
            self._print_saved_histories()
            return True

        if command.name == "load":
            if not command.args:
                self.console.print("[red]Usage: /load <filename>[/red]")
                return True
            try:
                loaded = self.history_manager.load_history(command.args[0])
                messages.clear()
                messages.extend(loaded)
                self._active_chat_file = sanitize_filename(command.args[0])
                self.console.print(f"[green]Loaded chat:[/green] {self._active_chat_file}")
                if messages:
                    self._print_conversation(messages)
            except (FileNotFoundError, ValueError) as exc:
                self.console.print(f"[red]{exc}[/red]")
            return True

        if command.name == "clear":
            messages.clear()
            self.console.print("[yellow]Conversation cleared.[/yellow]")
            return True

        if command.name == "model":
            if not command.args:
                self.console.print(f"[cyan]Current model:[/cyan] {current_model}")
                return True
            self.console.print(f"[cyan]Switched model to:[/cyan] {command.args[0]}")
            return True

        if command.name == "invalid":
            self.console.print("[red]Invalid command format.[/red]")
            return True

        self.console.print(f"[red]Unknown command:[/red] /{command.name}")
        self.console.print("Use /help to see available commands.")
        return True

    def _print_saved_histories(self) -> None:
        """Print saved markdown chat history files."""
        histories = self.history_manager.list_histories()
        if not histories:
            self.console.print("[yellow]No saved chats found.[/yellow]")
            return

        for index, path in enumerate(histories, start=1):
            self.console.print(f"{index} {path.name}")

    def _print_conversation(self, messages: list[dict[str, str]]) -> None:
        """Render existing chat turns in terminal-friendly format."""
        self.console.print("[bold]Loaded conversation[/bold]")
        for message in messages:
            role = message.get("role", "")
            content = message.get("content", "").strip()
            if not content:
                continue
            if role == "user":
                self.console.print(f"[bold green]You:[/bold green] {content}")
            elif role == "assistant":
                self.console.print(f"[bold magenta]AI:[/bold magenta] {content}")
        self.console.print()

    def _print_repl_help(self) -> None:
        """Print available slash commands for chat REPL."""
        self.console.print("[bold]REPL commands[/bold]")
        self.console.print("/help                show this help message")
        self.console.print("/save [--name]       save chat transcript")
        self.console.print("/save --update [f]   update active or named chat file")
        self.console.print("/model [MODEL]       show or switch model")
        self.console.print("/history             list saved chats")
        self.console.print("/load FILE           load a saved chat")
        self.console.print("/clear               clear current conversation")
        self.console.print("/bye                 exit chat")


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for executable scripts."""
    app = OllamaCLI(config=AppConfig(chats_dir=Path("chats")))
    return app.run(argv)
