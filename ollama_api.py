"""Client wrappers around Ollama's local HTTP API."""

from __future__ import annotations

import json
from typing import Any, Callable, Generator

import requests

from config import DEFAULT_API_BASE, DEFAULT_TIMEOUT_SECONDS


class OllamaAPIError(RuntimeError):
    """Raised when a call to Ollama fails."""


class OllamaClient:
    """HTTP client for interacting with a local Ollama instance."""

    def __init__(
        self,
        base_url: str = DEFAULT_API_BASE,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        """Initialize an Ollama API client."""
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()

    def list_models(self) -> list[str]:
        """Return the list of installed model names."""
        response = self._request("GET", "/tags")
        payload = response.json()
        models = payload.get("models", [])

        result: list[str] = []
        for model in models:
            if isinstance(model, dict) and isinstance(model.get("name"), str):
                result.append(model["name"])
        return result

    def pull_model(
        self,
        model_name: str,
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        """Download a model and stream progress updates via callback."""
        url = self._url("/pull")
        payload = {"name": model_name, "stream": True}

        try:
            response = self.session.post(
                url,
                json=payload,
                timeout=self.timeout_seconds,
                stream=True,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise OllamaAPIError(self._format_connection_error(exc)) from exc

        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError:
                continue

            if progress_callback is not None:
                progress_callback(chunk)

            if chunk.get("error"):
                raise OllamaAPIError(str(chunk["error"]))

            if chunk.get("done") is True:
                break

    def chat_stream(
        self,
        model_name: str,
        messages: list[dict[str, str]],
    ) -> Generator[str, None, None]:
        """Yield streamed assistant tokens for a chat request."""
        url = self._url("/chat")
        payload = {
            "model": model_name,
            "messages": messages,
            "stream": True,
        }

        try:
            response = self.session.post(
                url,
                json=payload,
                timeout=self.timeout_seconds,
                stream=True,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise OllamaAPIError(self._format_connection_error(exc)) from exc

        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError:
                continue

            if chunk.get("error"):
                raise OllamaAPIError(str(chunk["error"]))

            message = chunk.get("message", {})
            content = message.get("content")
            if isinstance(content, str) and content:
                yield content

            if chunk.get("done") is True:
                return

    def _request(self, method: str, endpoint: str) -> requests.Response:
        """Issue a non-streaming request and return its response."""
        url = self._url(endpoint)
        try:
            response = self.session.request(
                method,
                url,
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            raise OllamaAPIError(self._format_connection_error(exc)) from exc

    def _url(self, endpoint: str) -> str:
        """Build a full API URL from an endpoint path."""
        return f"{self.base_url}{endpoint}"

    @staticmethod
    def _format_connection_error(exc: requests.RequestException) -> str:
        """Create a user-friendly message for API failures."""
        base_msg = "Could not reach Ollama API at http://localhost:11434."
        details = str(exc)
        if details:
            return f"{base_msg} Details: {details}"
        return base_msg
