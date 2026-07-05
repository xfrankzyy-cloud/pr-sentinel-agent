import pytest

from sentinel.github_client import parse_pr_url


def test_parse_pr_url_extracts_ref():
    ref = parse_pr_url("https://github.com/openai/codex/pull/42")

    assert ref.owner == "openai"
    assert ref.repo == "codex"
    assert ref.number == 42


def test_parse_pr_url_rejects_invalid_url():
    with pytest.raises(ValueError):
        parse_pr_url("https://github.com/openai/codex/issues/42")
