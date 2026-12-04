from io import StringIO

from prompttest.assertions import AssertionResult
from prompttest.report import render_junit, render_pretty
from prompttest.runner import CaseResult, RunResult


def test_pretty_and_junit_escape_special_characters():
    result = RunResult(
        [
            CaseResult(
                suite="suite & co",
                case="case <one>",
                status="fail",
                path="x.yaml",
                output="a & b <c>",
                assertions=[
                    AssertionResult(
                        name="contains",
                        passed=False,
                        message="expected 'x' to appear",
                    )
                ],
                duration_s=0.01,
            )
        ]
    )
    pretty = StringIO()
    render_pretty(result, stream=pretty)
    text = pretty.getvalue()
    assert "FAIL" in text
    assert "case <one>" in text
    assert "1 failed" in text

    xml_stream = StringIO()
    render_junit(result, stream=xml_stream)
    xml = xml_stream.getvalue()
    assert "<failure" in xml
    assert "suite &amp; co" in xml or "suite & co" not in xml.split("output", 1)[0]
    assert "case &lt;one&gt;" in xml
    assert "&amp;" in xml
