from sentinel.graph import run_review_agent
from sentinel.sample_data import build_sample_pull_request


def test_sample_pr_detects_high_risk():
    result = run_review_agent(build_sample_pull_request())

    assert result.change_type == "bugfix"
    assert result.report.risk_level == "High"
    assert len(result.steps) == 3
    assert result.steps[-1].output["source"] in {"llm", "rule_fallback"}


def test_sample_pr_generates_markdown_report():
    result = run_review_agent(build_sample_pull_request())

    assert "## PR Sentinel Review" in result.report.markdown
    assert "### Potential Issues" in result.report.markdown
