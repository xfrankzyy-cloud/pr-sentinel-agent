from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PullRequestRef(BaseModel):
    owner: str
    repo: str
    number: int


class ChangedFile(BaseModel):
    filename: str
    status: str
    additions: int
    deletions: int
    patch: str | None = None


class PullRequestPayload(BaseModel):
    ref: PullRequestRef
    title: str
    body: str
    user: str
    html_url: str
    base_branch: str
    head_branch: str
    diff: str
    changed_files: list[ChangedFile]


RiskLevel = Literal["Low", "Medium", "High"]


class ReviewReport(BaseModel):
    summary: str
    risk_level: RiskLevel
    potential_issues: list[str] = Field(default_factory=list)
    suggested_tests: list[str] = Field(default_factory=list)
    suggested_comments: list[str] = Field(default_factory=list)
    markdown: str


class AgentStep(BaseModel):
    name: str
    description: str
    output: dict[str, object] = Field(default_factory=dict)


class ReviewResult(BaseModel):
    pr: PullRequestPayload
    change_type: str
    report: ReviewReport
    steps: list[AgentStep] = Field(default_factory=list)
