"""Model discovery, selection, and download workflows."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

from ollama_api import OllamaAPIError, OllamaClient


class ModelManager:
    """High-level model management for installed and downloadable models."""

    def __init__(self, client: OllamaClient, console: Console) -> None:
        """Initialize model manager dependencies."""
        self.client = client
        self.console = console

    def list_installed_models(self) -> list[str]:
        """Fetch installed models from Ollama."""
        return self.client.list_models()

    def display_models(self, models: list[str]) -> None:
        """Render installed model names in a table."""
        table = Table(title="Available models")
        table.add_column("#", style="cyan", justify="right")
        table.add_column("Model", style="green")

        for index, model in enumerate(models, start=1):
            table.add_row(str(index), model)

        table.add_row(str(len(models) + 1), "Download new model")
        self.console.print(table)

    def choose_model_interactive(self) -> str:
        """Prompt the user to choose or download a model."""
        while True:
            models = self.list_installed_models()
            if not models:
                self.console.print("[yellow]No installed models found.[/yellow]")
                model_name = Prompt.ask("Enter model name to download")
                self.pull_model_interactive(model_name)
                continue

            self.display_models(models)
            choice = Prompt.ask("Select model", default="1")

            if not choice.isdigit():
                self.console.print("[red]Please enter a number.[/red]")
                continue

            selected = int(choice)
            if 1 <= selected <= len(models):
                return models[selected - 1]

            if selected == len(models) + 1:
                model_name = Prompt.ask("Enter model name")
                self.pull_model_interactive(model_name)
                continue

            self.console.print("[red]Invalid selection.[/red]")

    def pull_model_interactive(self, model_name: str) -> None:
        """Download a model and print live progress updates."""
        model_name = model_name.strip()
        if not model_name:
            self.console.print("[red]Model name cannot be empty.[/red]")
            return

        self.console.print(f"[cyan]Downloading model:[/cyan] {model_name}")

        def on_progress(chunk: dict[str, Any]) -> None:
            """Render a single pull progress update."""
            status = chunk.get("status")
            completed = chunk.get("completed")
            total = chunk.get("total")

            if isinstance(status, str):
                if isinstance(completed, int) and isinstance(total, int) and total > 0:
                    percent = (completed / total) * 100
                    self.console.print(f"[dim]{status} ({percent:0.1f}%)[/dim]")
                else:
                    self.console.print(f"[dim]{status}[/dim]")

        try:
            self.client.pull_model(model_name, progress_callback=on_progress)
            self.console.print(f"[green]Model ready:[/green] {model_name}")
        except OllamaAPIError as exc:
            self.console.print(f"[red]Failed to pull model:[/red] {exc}")

    def print_models(self) -> None:
        """Print installed models or a friendly empty-state message."""
        try:
            models = self.list_installed_models()
        except OllamaAPIError as exc:
            self.console.print(f"[red]{exc}[/red]")
            return

        if not models:
            self.console.print("[yellow]No models are installed.[/yellow]")
            return

        self.display_models(models)
