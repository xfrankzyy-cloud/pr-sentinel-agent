from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, StateGraph

from sentinel.llm import build_review_with_llm
from sentinel.models import AgentStep, PullRequestPayload, ReviewReport, ReviewResult


class ReviewState(TypedDict, total=False):
    pr: PullRequestPayload
    strictness: str
    change_type: str
    summary: str
    risk_level: str
    potential_issues: list[str]
    suggested_tests: list[str]
    suggested_comments: list[str]
    report: ReviewReport
    steps: list[AgentStep]


def run_review_agent(pr: PullRequestPayload, strictness: str = "standard") -> ReviewResult:
    graph = StateGraph(ReviewState)
    graph.add_node("classify_change", classify_change)
    graph.add_node("analyze_risk", analyze_risk)
    graph.add_node("generate_report", generate_report)

    graph.set_entry_point("classify_change")
    graph.add_edge("classify_change", "analyze_risk")
    graph.add_edge("analyze_risk", "generate_report")
    graph.add_edge("generate_report", END)

    compiled = graph.compile()
    state = compiled.invoke({"pr": pr, "strictness": strictness, "steps": []})
    return ReviewResult(
        pr=pr,
        change_type=state["change_type"],
        report=state["report"],
        steps=state.get("steps", []),
    )


def classify_change(state: ReviewState) -> ReviewState:
    pr = state["pr"]
    filenames = [file.filename.lower() for file in pr.changed_files]

    if filenames and all(("test" in name or "spec" in name) for name in filenames):
        change_type = "test-only"
    elif any(name.endswith((".md", ".rst", ".txt")) for name in filenames):
        change_type = "documentation"
    elif any(name.endswith((".yml", ".yaml", ".toml", ".json", ".xml")) for name in filenames):
        change_type = "configuration"
    elif any("fix" in text.lower() for text in [pr.title, pr.body]):
        change_type = "bugfix"
    else:
        change_type = "feature-or-refactor"

    return {
        **state,
        "change_type": change_type,
        "steps": [
            *state.get("steps", []),
            AgentStep(
                name="classify_change",
                description="Classified the pull request by file types and PR text.",
                output={
                    "change_type": change_type,
                    "changed_files": len(pr.changed_files),
                },
            ),
        ],
    }


def analyze_risk(state: ReviewState) -> ReviewState:
    pr = state["pr"]
    changed_count = len(pr.changed_files)
    total_changes = sum(file.additions + file.deletions for file in pr.changed_files)
    filenames = [file.filename.lower() for file in pr.changed_files]
    diff_lower = pr.diff.lower()

    potential_issues: list[str] = []
    suggested_tests: list[str] = []
    suggested_comments: list[str] = []

    if total_changes > 500 or changed_count > 15:
        potential_issues.append("Large change set; review should focus on module boundaries and regression risk.")
    if any(keyword in diff_lower for keyword in ["password", "secret", "token", "api_key"]):
        potential_issues.append("Sensitive credential-like terms appear in the diff; verify no secret is committed.")
    if any(keyword in diff_lower for keyword in ["select *", "execute(", "raw sql", "innerhtml"]):
        potential_issues.append("Potential injection or unsafe rendering pattern detected; validate input handling.")
    if any(keyword in diff_lower for keyword in ["todo", "fixme"]):
        potential_issues.append("TODO/FIXME markers were introduced; confirm they are acceptable before merge.")
    if not any("test" in name or "spec" in name for name in filenames):
        suggested_tests.append("Add tests covering the main changed behavior and at least one failure path.")
    if any(name.endswith((".py", ".java", ".ts", ".tsx", ".js")) for name in filenames):
        suggested_tests.append("Add boundary-case tests for invalid input, empty input, and external API failure.")
    if state["change_type"] in {"configuration", "feature-or-refactor"}:
        suggested_tests.append("Run an integration or smoke test to confirm the application starts correctly.")

    if not potential_issues:
        potential_issues.append("No obvious high-risk pattern found by the heuristic pass.")
    if not suggested_tests:
        suggested_tests.append("Existing tests appear to be touched; verify they cover the changed behavior.")

    suggested_comments.append("Please confirm the changed behavior is covered by tests and documented where needed.")
    if total_changes > 500:
        suggested_comments.append("Consider splitting this PR if unrelated changes can be reviewed independently.")

    risk_level = "Low"
    if len(potential_issues) >= 2 or total_changes > 500:
        risk_level = "Medium"
    if any("credential" in issue.lower() or "injection" in issue.lower() for issue in potential_issues):
        risk_level = "High"

    return {
        **state,
        "summary": summarize_pr(pr, state["change_type"]),
        "risk_level": risk_level,
        "potential_issues": potential_issues,
        "suggested_tests": suggested_tests,
        "suggested_comments": suggested_comments,
        "steps": [
            *state.get("steps", []),
            AgentStep(
                name="analyze_risk",
                description="Detected review risks from diff size, keywords, file types, and test coverage signals.",
                output={
                    "risk_level": risk_level,
                    "total_changes": total_changes,
                    "changed_files": changed_count,
                    "potential_issues": potential_issues,
                    "suggested_tests": suggested_tests,
                },
            ),
        ],
    }


def generate_report(state: ReviewState) -> ReviewState:
    llm_error: str | None = None
    try:
        llm_report = build_review_with_llm(state["pr"], state["change_type"], state["strictness"])
    except Exception as exc:  # noqa: BLE001
        llm_report = None
        llm_error = f"{type(exc).__name__}: {exc}"

    if llm_report:
        return {
            **state,
            "report": llm_report,
            "steps": [
                *state.get("steps", []),
                AgentStep(
                    name="generate_report",
                    description="Generated the final review report with the configured LLM.",
                    output={"source": "llm", "risk_level": llm_report.risk_level},
                ),
            ],
        }

    data = {
        "summary": state["summary"],
        "risk_level": state["risk_level"],
        "potential_issues": state["potential_issues"],
        "suggested_tests": state["suggested_tests"],
        "suggested_comments": state["suggested_comments"],
    }
    report = ReviewReport(
        summary=data["summary"],
        risk_level=data["risk_level"],  # type: ignore[arg-type]
        potential_issues=data["potential_issues"],
        suggested_tests=data["suggested_tests"],
        suggested_comments=data["suggested_comments"],
        markdown=to_markdown(data),
    )
    return {
        **state,
        "report": report,
        "steps": [
            *state.get("steps", []),
            AgentStep(
                name="generate_report",
                description="Generated the final review report from rule-based fallback results.",
                output={
                    "source": "rule_fallback",
                    "risk_level": report.risk_level,
                    "llm_error": llm_error,
                },
            ),
        ],
    }


def summarize_pr(pr: PullRequestPayload, change_type: str) -> str:
    total_additions = sum(file.additions for file in pr.changed_files)
    total_deletions = sum(file.deletions for file in pr.changed_files)
    return (
        f"This PR appears to be a {change_type} change touching {len(pr.changed_files)} files "
        f"with +{total_additions}/-{total_deletions} lines. Title: {pr.title}"
    )


def to_markdown(data: dict) -> str:
    def bullet(items: list[str]) -> str:
        return "\n".join(f"- {item}" for item in items) if items else "- No major items found."

    return "\n\n".join(
        [
            "## PR Sentinel Review",
            f"### Summary\n{data['summary']}",
            f"### Risk Level\n{data['risk_level']}",
            f"### Potential Issues\n{bullet(data['potential_issues'])}",
            f"### Suggested Tests\n{bullet(data['suggested_tests'])}",
            f"### Suggested Review Comments\n{bullet(data['suggested_comments'])}",
        ]
    )
