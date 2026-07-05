from __future__ import annotations

from sentinel.models import ChangedFile, PullRequestPayload, PullRequestRef


def build_sample_pull_request() -> PullRequestPayload:
    diff = """diff --git a/app.py b/app.py
index 1111111..2222222 100644
--- a/app.py
+++ b/app.py
@@ -1,4 +1,9 @@
 import requests
 
-API_TOKEN = ""
+API_TOKEN = "demo-token-123"
+
+def fetch_user(user_id):
+    # TODO: add retry and timeout handling
+    query = "select * from users where id = " + user_id
+    return requests.get("https://api.example.com/users/" + user_id).json()
"""
    return PullRequestPayload(
        ref=PullRequestRef(owner="demo", repo="unsafe-service", number=7),
        title="fix user lookup token handling",
        body="Adds user lookup logic and temporary token handling for debugging.",
        user="demo-author",
        html_url="https://github.com/demo/unsafe-service/pull/7",
        base_branch="main",
        head_branch="fix-user-lookup",
        diff=diff,
        changed_files=[
            ChangedFile(
                filename="app.py",
                status="modified",
                additions=7,
                deletions=1,
                patch=diff,
            )
        ],
    )
