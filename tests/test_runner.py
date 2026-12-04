from pathlib import Path

from prompttest.loader import load_suite
from prompttest.runner import run_suites


def _write_suite(tmp_path: Path, body: str, name: str = "tests.yaml") -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_mock_cases_pass_and_fail(tmp_path: Path):
    path = _write_suite(
        tmp_path,
        """
name: demo
prompt: "Label: {{text}}"
provider:
  name: mock
  responses:
    ok: "bug"
    bad: "feature"
cases:
  - name: ok
    vars:
      text: "it crashes"
    expect:
      - equals: bug
  - name: bad
    vars:
      text: "it crashes"
    expect:
      - equals: bug
  - name: later
    skip: true
    vars:
      text: "x"
    expect:
      - equals: nope
""",
    )
    result = run_suites([load_suite(path)])
    assert [item.status for item in result.results] == ["pass", "fail", "skip"]
    assert result.passed == 1
    assert result.failed == 1
    assert result.skipped == 1
    assert result.exit_code == 1
    assert result.results[1].output == "feature"


def test_missing_var_and_missing_mock_are_errors(tmp_path: Path):
    path = _write_suite(
        tmp_path,
        """
name: demo
prompt: "{{need}}"
provider:
  name: mock
cases:
  - name: missing-var
    vars: {}
    expect:
      - contains: x
  - name: missing-mock
    vars:
      need: hi
    expect:
      - contains: x
""",
    )
    result = run_suites([load_suite(path)])
    assert result.errors == 2
    assert result.exit_code == 2
    assert "Missing template variable: need" in (result.results[0].error or "")
    assert "No mock response" in (result.results[1].error or "")


def test_case_level_response_overrides_map(tmp_path: Path):
    path = _write_suite(
        tmp_path,
        """
prompt: "go"
provider:
  name: mock
  responses:
    one: "from-map"
cases:
  - name: one
    response: "from-case"
    expect:
      - equals: from-case
""",
    )
    result = run_suites([load_suite(path)])
    assert result.exit_code == 0
    assert result.results[0].output == "from-case"
