from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from sentinel.github_client import GitHubClient, GitHubError, parse_pr_url
from sentinel.graph import run_review_agent
from sentinel.sample_data import build_sample_pull_request


load_dotenv(override=True)


st.set_page_config(page_title="PR Sentinel", page_icon="PS", layout="wide")

st.title("PR Sentinel")
st.caption("Agentic GitHub pull request review demo")

with st.sidebar:
    st.header("Settings")
    strictness = st.select_slider(
        "Review strictness",
        options=["light", "standard", "strict"],
        value="standard",
    )
    post_enabled = st.toggle("Enable GitHub comment publishing", value=False)

    st.divider()
    st.write("Runtime")
    st.code(
        "\n".join(
            [
                f"OPENAI_API_KEY={'set' if os.getenv('OPENAI_API_KEY') else 'missing'}",
                f"OPENAI_BASE_URL={os.getenv('OPENAI_BASE_URL', 'missing')}",
                f"GITHUB_TOKEN={'set' if os.getenv('GITHUB_TOKEN') else 'missing'}",
                f"OPENAI_MODEL={os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')}",
            ]
        )
    )

pr_url = st.text_input(
    "GitHub PR URL",
    placeholder="https://github.com/owner/repo/pull/123",
)

col_analyze, col_sample, col_clear = st.columns([1, 1, 4])
with col_analyze:
    analyze = st.button("Analyze", type="primary", use_container_width=True)
with col_sample:
    sample = st.button("Run Sample PR", use_container_width=True)
with col_clear:
    if st.button("Clear", use_container_width=False):
        st.session_state.pop("review_result", None)
        st.session_state.pop("pr_ref", None)
        st.rerun()

if sample:
    with st.status("Review agent is running on sample data...", expanded=True) as status:
        st.write("Loading sample PR payload")
        pr_payload = build_sample_pull_request()
        st.write("Analyzing sample changes through the LangGraph workflow")
        result = run_review_agent(pr_payload, strictness=strictness)
        status.update(label="Sample review complete", state="complete")

    st.session_state["review_result"] = result
    st.session_state["pr_ref"] = pr_payload.ref

if analyze:
    if not pr_url.strip():
        st.error("Please enter a GitHub pull request URL.")
    else:
        try:
            pr_ref = parse_pr_url(pr_url)
            client = GitHubClient(token=os.getenv("GITHUB_TOKEN"))
            with st.status("Review agent is running...", expanded=True) as status:
                st.write("Fetching PR metadata and diff")
                pr_payload = client.fetch_pull_request(pr_ref)
                st.write("Analyzing changes through the LangGraph workflow")
                result = run_review_agent(pr_payload, strictness=strictness)
                status.update(label="Review complete", state="complete")

            st.session_state["review_result"] = result
            st.session_state["pr_ref"] = pr_ref
        except (GitHubError, ValueError) as exc:
            st.error(str(exc))
        except Exception as exc:  # noqa: BLE001
            st.error(f"Unexpected error: {exc}")

result = st.session_state.get("review_result")
if result:
    report = result.report
    steps = getattr(result, "steps", [])
    report_source = "unknown"
    if steps:
        report_source = str(steps[-1].output.get("source", "unknown"))

    st.subheader("Review Report")
    st.markdown(report.markdown)

    left, middle, right = st.columns(3)
    with left:
        st.metric("Risk Level", report.risk_level)
    with middle:
        st.metric("Report Source", report_source)
    with right:
        st.metric("Changed Files", len(result.pr.changed_files))

    with st.expander("Changed files", expanded=False):
        for file in result.pr.changed_files:
            st.write(f"- `{file.filename}` `{file.status}` +{file.additions} -{file.deletions}")

    with st.expander("Agent execution steps", expanded=True):
        if not steps:
            st.info("No execution steps found. Click Analyze or Run Sample PR again to generate step logs.")
        for index, step in enumerate(steps, start=1):
            st.markdown(f"**{index}. {step.name}**")
            st.caption(step.description)
            st.json(step.output)

    with st.expander("Raw agent state", expanded=False):
        st.json(result.model_dump())

    if post_enabled:
        st.divider()
        st.subheader("Human Approval")
        st.warning("This will publish a general comment to the GitHub PR.")
        if st.button("Post Review Comment", type="primary"):
            try:
                pr_ref = st.session_state["pr_ref"]
                client = GitHubClient(token=os.getenv("GITHUB_TOKEN"))
                client.create_issue_comment(pr_ref, report.markdown)
                st.success("Review comment posted.")
            except Exception as exc:  # noqa: BLE001
                st.error(f"Failed to post comment: {exc}")
