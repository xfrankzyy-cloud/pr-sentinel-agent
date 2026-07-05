# PR Sentinel

PR Sentinel is a local agentic demo for reviewing GitHub pull requests.
It fetches PR metadata and diff content, runs a LangGraph workflow, and generates
a structured code review report.

## What It Demonstrates

- GitHub PR URL parsing
- GitHub REST API tool use
- LangGraph workflow orchestration
- Stateful agent execution
- Rule-based risk analysis fallback
- LLM structured JSON review generation
- Human-in-the-loop approval before publishing comments
- Agent execution step logs for debugging and interviews

## Architecture

```text
Streamlit UI
  -> GitHub PR URL / Sample PR
  -> GitHubClient
  -> PullRequestPayload
  -> LangGraph Review Agent
      -> classify_change
      -> analyze_risk
      -> generate_report
  -> ReviewReport
  -> UI display / optional GitHub comment
```

## Project Structure

```text
pr-sentinel/
  app.py
  requirements.txt
  .env.example
  sentinel/
    github_client.py
    graph.py
    llm.py
    models.py
    sample_data.py
  tests/
    test_graph.py
    test_github_client.py
```

## Setup

Create and activate a virtual environment:

```powershell
py -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Create local environment config:

```powershell
copy .env.example .env
```

Optional `.env` values:

```env
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini
OPENAI_BASE_URL=
GITHUB_TOKEN=
```

`OPENAI_API_KEY` is optional. Without it, PR Sentinel uses rule-based fallback
analysis.

`OPENAI_BASE_URL` is optional. Set it when using an OpenAI-compatible provider.

`GITHUB_TOKEN` is optional for reading public PRs, but required for posting PR
comments.

## Run Locally

```powershell
python -m streamlit run app.py
```

Open:

```text
http://localhost:8501
```

## Full Demo Flow

### 1. Run Sample PR

Use this first when explaining the project in an interview.

1. Start the app.
2. Click `Run Sample PR`.
3. Read the generated review report.
4. Open `Agent execution steps`.
5. Explain the three workflow nodes:
   - `classify_change`
   - `analyze_risk`
   - `generate_report`

The sample PR intentionally contains token-like text, SQL-like text, and a TODO,
so the fallback analyzer should produce a high-risk report.

### 2. Analyze a Real Public PR

1. Find a public GitHub PR URL.
2. Paste it into `GitHub PR URL`.
3. Select review strictness.
4. Click `Analyze`.
5. Review:
   - risk level
   - changed files
   - suggested tests
   - suggested review comments
   - agent execution steps

### 3. Use LLM Review

1. Add `OPENAI_API_KEY` to `.env`.
2. Optionally set `OPENAI_MODEL`.
3. Restart Streamlit.
4. Analyze a PR again.

When configured, `generate_report` uses the LLM path. Otherwise it uses the
rule-based fallback path.

### 4. Publish a GitHub Comment

Only use this on a PR you own or are allowed to comment on.

1. Add `GITHUB_TOKEN` to `.env`.
2. Restart Streamlit.
3. Analyze a PR.
4. Enable `Enable GitHub comment publishing`.
5. Review the report.
6. Click `Post Review Comment`.

This is the human-in-the-loop part of the project. The agent does not publish
comments automatically.

## Run Tests

```powershell
python -m pytest
```

## Interview Pitch

PR Sentinel is a GitHub PR review agent. It parses a PR URL, fetches real PR
context through the GitHub API, runs a LangGraph workflow to classify changes,
analyze risks, and generate a structured review report. It supports LLM JSON
output when an API key is configured, and falls back to rule-based analysis when
the model is unavailable. Publishing comments is gated behind human approval.
