# Contributing to prompttest

Thanks for helping. Useful contributions include a new assertion, a provider, an example suite, or a fix to the docs.

Browse [good first issues](https://github.com/metraflaxtech-png/prompttest/labels/good%20first%20issue) if you want a concrete starting point.

## Quick start

```bash
git clone https://github.com/metraflaxtech-png/prompttest.git
cd prompttest
python3 -m pip install -e ".[dev]"
python3 -m pytest
prompttest lint examples
prompttest run examples
```

Python 3.10 or newer is required. The runtime dependency is PyYAML; the OpenAI-compatible provider uses only the standard library.

## Project layout

```
src/prompttest/           # CLI, loader, runner, assertions, providers
examples/                 # suites that CI runs with the mock provider
tests/                    # unit and CLI tests
```

## Adding an assertion

1. Implement it in `src/prompttest/assertions.py` and register it in `_ASSERTIONS`.
2. Add unit tests in `tests/test_assertions.py` for both a pass and a fail.
3. Document it in the assertions table in `README.md`.

Keep the assertion total-function: bad input (wrong type, invalid regex, unparseable JSON) should return a failed `AssertionResult` with a clear message, not raise.

## Adding a provider

1. Add a module under `src/prompttest/providers/`.
2. Implement `complete(self, prompt, case) -> str` and raise `ProviderError` for expected failures (missing key, HTTP error, unexpected payload).
3. Register aliases in `build_provider`.
4. Prefer the standard library for HTTP. If a test would need a live API key, mock the transport instead.

## Example suites

Examples in `examples/` must pass under the mock provider, because CI runs `prompttest run examples` with no API key. Keep prompts short, and keep mock replies realistic enough that the assertions mean something.

## Pull request process

- Keep PRs focused: one assertion, one provider, or one fix.
- Include tests for behavior changes.
- Run `python3 -m pytest` and `prompttest run examples` locally.
- Be kind: see the [Code of Conduct](CODE_OF_CONDUCT.md).
- A maintainer will review, usually within a few days.
