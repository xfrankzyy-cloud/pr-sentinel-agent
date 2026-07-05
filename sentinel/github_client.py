from __future__ import annotations

import re
from dataclasses import dataclass

import requests

from sentinel.models import ChangedFile, PullRequestPayload, PullRequestRef


PR_URL_RE = re.compile(
    r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<number>\d+)/?$"
)


class GitHubError(RuntimeError):
    """Raised when GitHub API access fails."""


def parse_pr_url(url: str) -> PullRequestRef:
    match = PR_URL_RE.match(url.strip())
    if not match:
        raise ValueError("Invalid GitHub PR URL. Expected https://github.com/owner/repo/pull/123")
    return PullRequestRef(
        owner=match.group("owner"),
        repo=match.group("repo"),
        number=int(match.group("number")),
    )


@dataclass
class GitHubClient:
    token: str | None = None

    @property
    def headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def fetch_pull_request(self, ref: PullRequestRef) -> PullRequestPayload:
        pr = self._get(f"/repos/{ref.owner}/{ref.repo}/pulls/{ref.number}")
        files = self._get(f"/repos/{ref.owner}/{ref.repo}/pulls/{ref.number}/files")
        diff = self._get_diff(ref)

        changed_files = [
            ChangedFile(
                filename=item["filename"],
                status=item["status"],
                additions=item["additions"],
                deletions=item["deletions"],
                patch=item.get("patch"),
            )
            for item in files
        ]

        return PullRequestPayload(
            ref=ref,
            title=pr.get("title") or "",
            body=pr.get("body") or "",
            user=pr.get("user", {}).get("login", "unknown"),
            html_url=pr.get("html_url") or "",
            base_branch=pr.get("base", {}).get("ref", ""),
            head_branch=pr.get("head", {}).get("ref", ""),
            diff=diff,
            changed_files=changed_files,
        )

    def create_issue_comment(self, ref: PullRequestRef, body: str) -> None:
        if not self.token:
            raise GitHubError("GITHUB_TOKEN is required to publish comments.")
        self._post(f"/repos/{ref.owner}/{ref.repo}/issues/{ref.number}/comments", {"body": body})

    def _get(self, path: str):
        url = f"https://api.github.com{path}"
        response = requests.get(url, headers=self.headers, timeout=30)
        if response.status_code >= 400:
            raise GitHubError(f"GitHub API error {response.status_code}: {response.text[:300]}")
        return response.json()

    def _post(self, path: str, payload: dict[str, str]) -> None:
        url = f"https://api.github.com{path}"
        response = requests.post(url, headers=self.headers, json=payload, timeout=30)
        if response.status_code >= 400:
            raise GitHubError(f"GitHub API error {response.status_code}: {response.text[:300]}")

    def _get_diff(self, ref: PullRequestRef) -> str:
        url = f"https://github.com/{ref.owner}/{ref.repo}/pull/{ref.number}.diff"
        headers = dict(self.headers)
        headers["Accept"] = "application/vnd.github.v3.diff"
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code >= 400:
            raise GitHubError(f"Failed to fetch PR diff {response.status_code}: {response.text[:300]}")
        return response.text
