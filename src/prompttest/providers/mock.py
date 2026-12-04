"""Fixture provider: returns canned responses so suites can run without an API key."""

from __future__ import annotations

from prompttest.errors import ProviderError
from prompttest.model import Case, ProviderConfig


class MockProvider:
    name = "mock"

    def __init__(self, config: ProviderConfig) -> None:
        self._responses = config.responses
        self._default = config.default_response

    def complete(self, prompt: str, case: Case) -> str:
        del prompt  # The fixture is keyed by case, not by rendered prompt.
        if case.response is not None:
            return case.response
        if case.name in self._responses:
            return self._responses[case.name]
        if "*" in self._responses:
            return self._responses["*"]
        if self._default is not None:
            return self._default
        raise ProviderError(
            f"No mock response for case {case.name!r}. "
            "Set `response` on the case, or `provider.responses` / "
            "`provider.default_response` in the suite."
        )
