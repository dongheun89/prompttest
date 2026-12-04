from pathlib import Path

import pytest

from prompttest.errors import SuiteLoadError
from prompttest.loader import discover_suite_files, load_suite


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_loads_prompt_file_and_cases(tmp_path: Path):
    _write(tmp_path / "prompt.md", "Say {{word}}.")
    suite_path = _write(
        tmp_path / "prompttest.yaml",
        """
name: demo
prompt_file: prompt.md
provider:
  name: mock
  default_response: "hi"
cases:
  - name: one
    vars:
      word: hello
    expect:
      - contains: hello
""",
    )
    suite = load_suite(suite_path)
    assert suite.name == "demo"
    assert suite.prompt_template == "Say {{word}}."
    assert suite.provider.name == "mock"
    assert suite.provider.default_response == "hi"
    assert len(suite.cases) == 1
    assert suite.cases[0].name == "one"
    assert suite.cases[0].vars == {"word": "hello"}


def test_rejects_both_prompt_and_prompt_file(tmp_path: Path):
    path = _write(
        tmp_path / "tests.yaml",
        """
prompt: inline
prompt_file: prompt.md
cases:
  - name: a
    expect:
      - contains: x
""",
    )
    with pytest.raises(SuiteLoadError, match="either `prompt` or `prompt_file`"):
        load_suite(path)


def test_rejects_duplicate_case_names(tmp_path: Path):
    path = _write(
        tmp_path / "tests.yaml",
        """
prompt: hi
cases:
  - name: a
    expect:
      - contains: x
  - name: a
    expect:
      - contains: y
""",
    )
    with pytest.raises(SuiteLoadError, match="duplicate case name 'a'"):
        load_suite(path)


def test_discover_skips_venv_and_finds_named_files(tmp_path: Path):
    _write(
        tmp_path / "examples" / "one" / "tests.yaml",
        "prompt: x\ncases:\n  - name: a\n    expect:\n      - contains: x\n",
    )
    _write(
        tmp_path / "custom.prompttest.yaml",
        "prompt: x\ncases:\n  - name: a\n    expect:\n      - contains: x\n",
    )
    _write(
        tmp_path / ".venv" / "tests.yaml",
        "prompt: ignore\ncases:\n  - name: a\n    expect:\n      - contains: x\n",
    )
    found = {path.name for path in discover_suite_files([tmp_path])}
    assert found == {"tests.yaml", "custom.prompttest.yaml"}


def test_missing_path_raises(tmp_path: Path):
    with pytest.raises(SuiteLoadError, match="does not exist"):
        discover_suite_files([tmp_path / "missing"])
