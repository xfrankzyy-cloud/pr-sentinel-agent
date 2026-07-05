from __future__ import annotations

import json
import os

from openai import OpenAI

from sentinel.models import PullRequestPayload, ReviewReport


def build_review_with_llm(pr: PullRequestPayload, change_type: str, strictness: str) -> ReviewReport | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    base_url = os.getenv("OPENAI_BASE_URL")
    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    diff_excerpt = pr.diff[:18000]

    prompt = f"""
You are a senior code reviewer. Review this GitHub pull request.

Return strict JSON with these keys:
summary: string
risk_level: one of Low, Medium, High
potential_issues: array of strings
suggested_tests: array of strings
suggested_comments: array of strings

Review strictness: {strictness}
Change type: {change_type}
PR title: {pr.title}
PR body: {pr.body}
Changed files: {[file.filename for file in pr.changed_files]}
Diff excerpt:
{diff_excerpt}
"""

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You produce practical, concise pull request reviews."},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    content = response.choices[0].message.content or "{}"
    data = json.loads(content)
    return ReviewReport(
        summary=data.get("summary", ""),
        risk_level=data.get("risk_level", "Medium"),
        potential_issues=data.get("potential_issues", []),
        suggested_tests=data.get("suggested_tests", []),
        suggested_comments=data.get("suggested_comments", []),
        markdown=_to_markdown(data),
    )


def _to_markdown(data: dict) -> str:
    def bullet(items: list[str]) -> str:
        if not items:
            return "- No major items found."
        return "\n".join(f"- {item}" for item in items)

    return "\n\n".join(
        [
            "## PR Sentinel Review",
            f"### Summary\n{data.get('summary', '')}",
            f"### Risk Level\n{data.get('risk_level', 'Medium')}",
            f"### Potential Issues\n{bullet(data.get('potential_issues', []))}",
            f"### Suggested Tests\n{bullet(data.get('suggested_tests', []))}",
            f"### Suggested Review Comments\n{bullet(data.get('suggested_comments', []))}",
        ]
    )
