import json
from pathlib import Path

import pytest

from prompttest.errors import ProviderError
from prompttest.loader import load_suite
from prompttest.model import Case, ProviderConfig
from prompttest.providers.openai_compat import OpenAICompatProvider
from prompttest.runner import run_suites


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status = status

    def read(self):
        if isinstance(self._payload, bytes):
            return self._payload
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_reads_message_content(monkeypatch):
    captured = {}

    def opener(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["auth"] = request.get_header("Authorization")
        return _FakeResponse(
            {"choices": [{"message": {"content": "  bug  "}}]}
        )

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    provider = OpenAICompatProvider(
        ProviderConfig(name="openai", model="gpt-4o-mini", temperature=0.0, timeout=9),
        opener=opener,
    )
    output = provider.complete("hello", Case(name="x", expect=[{"equals": "bug"}]))
    assert output == "  bug  "
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["timeout"] == 9
    assert captured["body"]["model"] == "gpt-4o-mini"
    assert captured["body"]["messages"][0]["content"] == "hello"
    assert captured["auth"] == "Bearer sk-test"


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("PROMPTTEST_API_KEY", raising=False)
    provider = OpenAICompatProvider(ProviderConfig(name="openai"))
    with pytest.raises(ProviderError, match="No API key"):
        provider.complete("x", Case(name="x", expect=[{"contains": "x"}]))


def test_unexpected_shape_raises(monkeypatch):
    monkeypatch.setenv("PROMPTTEST_API_KEY", "sk-test")
    provider = OpenAICompatProvider(
        ProviderConfig(name="openai"),
        opener=lambda request, timeout: _FakeResponse({"error": "nope"}),
    )
    with pytest.raises(ProviderError, match="Unexpected API response shape"):
        provider.complete("x", Case(name="x", expect=[{"contains": "x"}]))


def test_runner_uses_injected_provider_override_with_env(tmp_path: Path, monkeypatch):
    # Keep this at the suite/runner layer: override to openai should fail without a key.
    path = tmp_path / "tests.yaml"
    path.write_text(
        """
prompt: "Hi"
provider:
  name: mock
  default_response: "ok"
cases:
  - name: one
    expect:
      - equals: ok
""",
        encoding="utf-8",
    )
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("PROMPTTEST_API_KEY", raising=False)
    result = run_suites([load_suite(path)], provider_override="openai")
    assert result.errors == 1
    assert "No API key" in (result.results[0].error or "")
