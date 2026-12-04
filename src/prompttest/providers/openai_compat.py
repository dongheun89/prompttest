"""OpenAI-compatible Chat Completions provider (stdlib HTTP only)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from prompttest.errors import ProviderError
from prompttest.model import Case, ProviderConfig

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"


class OpenAICompatProvider:
    name = "openai"

    def __init__(
        self,
        config: ProviderConfig,
        *,
        opener: Any | None = None,
    ) -> None:
        self._config = config
        self._opener = opener or urllib.request.urlopen

    def complete(self, prompt: str, case: Case) -> str:
        del case
        api_key = os.environ.get(self._config.api_key_env, "").strip()
        if not api_key and self._config.api_key_env != "OPENAI_API_KEY":
            # Fall back to the common name if a custom env var is empty.
            api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            # Prompt-specific alias used in the README.
            api_key = os.environ.get("PROMPTTEST_API_KEY", "").strip()
        if not api_key:
            raise ProviderError(
                f"No API key found. Set the {self._config.api_key_env} "
                "environment variable (or PROMPTTEST_API_KEY)."
            )

        model = self._config.model or DEFAULT_MODEL
        base_url = (self._config.base_url or DEFAULT_BASE_URL).rstrip("/")
        url = f"{base_url}/chat/completions"
        payload = {
            "model": model,
            "temperature": self._config.temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with self._opener(request, timeout=self._config.timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ProviderError(
                f"OpenAI-compatible API returned HTTP {exc.code}: {detail[:500]}"
            ) from exc
        except urllib.error.URLError as exc:
            raise ProviderError(f"OpenAI-compatible API request failed: {exc.reason}") from exc
        except TimeoutError as exc:
            raise ProviderError(
                f"OpenAI-compatible API timed out after {self._config.timeout}s"
            ) from exc

        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError(f"API returned a non-JSON body: {exc}") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"Unexpected API response shape: {data!r}") from exc
        if content is None:
            raise ProviderError("API returned an empty message content")
        return content if isinstance(content, str) else str(content)
