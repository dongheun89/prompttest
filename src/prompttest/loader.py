"""Load and validate YAML prompttest suites."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import yaml

from prompttest.errors import SuiteLoadError
from prompttest.model import Case, ProviderConfig, Suite

SUITE_FILENAMES = frozenset(
    {
        "prompttest.yaml",
        "prompttest.yml",
        "tests.yaml",
        "tests.yml",
    }
)
SKIP_DIR_NAMES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "__pycache__",
        "node_modules",
        ".mypy_cache",
        ".pytest_cache",
        "dist",
        "build",
        ".eggs",
    }
)


def discover_suite_files(paths: Iterable[Path]) -> list[Path]:
    """Expand files and directories into a de-duplicated list of suite files."""
    found: list[Path] = []
    seen: set[Path] = set()

    def _add(path: Path) -> None:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            found.append(path)

    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise SuiteLoadError(f"Path does not exist: {path}")
        if path.is_file():
            _add(path)
            continue
        if not path.is_dir():
            raise SuiteLoadError(f"Not a file or directory: {path}")
        for candidate in sorted(path.rglob("*")):
            if not candidate.is_file():
                continue
            if any(part in SKIP_DIR_NAMES for part in candidate.parts):
                continue
            name = candidate.name
            if name in SUITE_FILENAMES or name.endswith(".prompttest.yaml") or name.endswith(
                ".prompttest.yml"
            ):
                _add(candidate)

    if not found:
        searched = ", ".join(str(p) for p in paths) or "."
        raise SuiteLoadError(
            "No suite files found under "
            f"{searched}. Looked for prompttest.yaml, tests.yaml, "
            "or *.prompttest.yaml."
        )
    return found


def load_suites(paths: Iterable[Path]) -> list[Suite]:
    """Load every suite file discovered under *paths*."""
    files = discover_suite_files(paths)
    return [load_suite(path) for path in files]


def load_suite(path: Path) -> Suite:
    """Parse one YAML suite file."""
    path = Path(path)
    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SuiteLoadError(f"Cannot read {path}: {exc}") from exc

    try:
        data = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise SuiteLoadError(f"Invalid YAML in {path}: {exc}") from exc

    if data is None:
        raise SuiteLoadError(f"{path} is empty")
    if not isinstance(data, dict):
        raise SuiteLoadError(f"{path}: suite file must be a YAML mapping at the top level")

    name = data.get("name") or path.parent.name or path.stem
    if not isinstance(name, str) or not name.strip():
        raise SuiteLoadError(f"{path}: `name` must be a non-empty string when set")
    name = name.strip()

    prompt_template = _load_prompt(data, path)
    provider = _load_provider(data.get("provider"), path)
    cases = _load_cases(data.get("cases"), path)
    return Suite(
        name=name,
        path=path,
        prompt_template=prompt_template,
        provider=provider,
        cases=cases,
    )


def _load_prompt(data: dict[str, Any], path: Path) -> str:
    has_prompt = "prompt" in data and data["prompt"] is not None
    has_file = "prompt_file" in data and data["prompt_file"] is not None
    if has_prompt and has_file:
        raise SuiteLoadError(f"{path}: set either `prompt` or `prompt_file`, not both")
    if not has_prompt and not has_file:
        raise SuiteLoadError(f"{path}: suite must set `prompt` or `prompt_file`")

    if has_file:
        if not isinstance(data["prompt_file"], str) or not data["prompt_file"].strip():
            raise SuiteLoadError(f"{path}: `prompt_file` must be a path string")
        prompt_path = (path.parent / data["prompt_file"]).resolve()
        if not prompt_path.is_file():
            raise SuiteLoadError(f"{path}: prompt file not found: {data['prompt_file']}")
        try:
            return prompt_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SuiteLoadError(f"{path}: cannot read prompt file: {exc}") from exc

    prompt = data["prompt"]
    if not isinstance(prompt, str) or not prompt.strip():
        raise SuiteLoadError(f"{path}: `prompt` must be a non-empty string")
    return prompt


def _load_provider(raw: Any, path: Path) -> ProviderConfig:
    if raw is None:
        return ProviderConfig()
    if isinstance(raw, str):
        return ProviderConfig(name=raw.strip())
    if not isinstance(raw, dict):
        raise SuiteLoadError(f"{path}: `provider` must be a string or a mapping")

    name = raw.get("name", "mock")
    if not isinstance(name, str) or not name.strip():
        raise SuiteLoadError(f"{path}: `provider.name` must be a non-empty string")

    responses: dict[str, str] = {}
    raw_responses = raw.get("responses") or {}
    if not isinstance(raw_responses, dict):
        raise SuiteLoadError(f"{path}: `provider.responses` must be a mapping of case name to output")
    for key, value in raw_responses.items():
        if not isinstance(key, str):
            raise SuiteLoadError(f"{path}: response keys must be case name strings")
        if value is None:
            raise SuiteLoadError(f"{path}: mock response for {key!r} is empty")
        responses[key] = value if isinstance(value, str) else str(value)

    default_response = raw.get("default_response")
    if default_response is not None and not isinstance(default_response, str):
        default_response = str(default_response)

    model = raw.get("model")
    if model is not None and not isinstance(model, str):
        raise SuiteLoadError(f"{path}: `provider.model` must be a string")

    base_url = raw.get("base_url")
    if base_url is not None and not isinstance(base_url, str):
        raise SuiteLoadError(f"{path}: `provider.base_url` must be a string")

    temperature = raw.get("temperature", 0.0)
    try:
        temperature = float(temperature)
    except (TypeError, ValueError) as exc:
        raise SuiteLoadError(f"{path}: `provider.temperature` must be a number") from exc

    timeout = raw.get("timeout", 30.0)
    try:
        timeout = float(timeout)
    except (TypeError, ValueError) as exc:
        raise SuiteLoadError(f"{path}: `provider.timeout` must be a number") from exc

    api_key_env = raw.get("api_key_env", "OPENAI_API_KEY")
    if not isinstance(api_key_env, str) or not api_key_env.strip():
        raise SuiteLoadError(f"{path}: `provider.api_key_env` must be a non-empty string")

    return ProviderConfig(
        name=name.strip(),
        responses=responses,
        default_response=default_response,
        model=model.strip() if isinstance(model, str) and model.strip() else model,
        base_url=base_url.strip() if isinstance(base_url, str) and base_url.strip() else base_url,
        temperature=temperature,
        timeout=timeout,
        api_key_env=api_key_env.strip(),
    )


def _load_cases(raw: Any, path: Path) -> list[Case]:
    if raw is None:
        raise SuiteLoadError(f"{path}: suite must include a non-empty `cases` list")
    if not isinstance(raw, list) or not raw:
        raise SuiteLoadError(f"{path}: `cases` must be a non-empty list")

    cases: list[Case] = []
    seen: set[str] = set()
    for index, item in enumerate(raw):
        loc = f"{path}: cases[{index}]"
        if not isinstance(item, dict):
            raise SuiteLoadError(f"{loc} must be a mapping")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SuiteLoadError(f"{loc}: `name` is required")
        name = name.strip()
        if name in seen:
            raise SuiteLoadError(f"{path}: duplicate case name {name!r}")
        seen.add(name)

        variables = item.get("vars") or {}
        if not isinstance(variables, dict):
            raise SuiteLoadError(f"{loc} ({name}): `vars` must be a mapping")

        expect = item.get("expect")
        if expect is None:
            raise SuiteLoadError(f"{loc} ({name}): `expect` is required")
        if not isinstance(expect, list):
            raise SuiteLoadError(f"{loc} ({name}): `expect` must be a list")

        response = item.get("response")
        if response is not None and not isinstance(response, str):
            response = str(response)

        skip = bool(item.get("skip", False))
        cases.append(
            Case(
                name=name,
                vars=variables,
                expect=expect,
                response=response,
                skip=skip,
            )
        )
    return cases
