# ADR-001 — Development environment and initial architecture

**Date:** 23 December 2026  
**Status:** Accepted for initial implementation

## Context
Analytz AI is being rebuilt from scratch on a Windows laptop with 8 GB RAM. It must show working incremental GitHub progress and support data analysis with optional AI planning. Installing a large container/LLM stack locally would add memory pressure and distract from learning the backend fundamentals.

## Decision
- Use **Python 3.12** isolated in **uv** (`.venv`, `pyproject.toml`, `uv.lock`).
- Use **FastAPI** for HTTP endpoints, **Pandas** for bounded transformations, **DuckDB** for analytics, and **SQLite** for initial metadata.
- Use **Pytest, Ruff and mypy** for checks in local development and GitHub Actions.
- Initially run only the Python backend locally. Add React/TypeScript frontend later (M07).
- Use an **optional hosted LLM** to propose typed plans; deterministic tools execute them after validation/approval. CI uses no paid model API.
- Build container images using **GitHub Actions or Codespaces**; Docker Desktop is not required on the 8 GB machine.
- Keep legacy ZIP outside the new public repository; only non-sensitive sample data may be checked in.

## Consequences and trade-offs
**Benefits:** reproducible environment, low local memory cost, focused learning, clear testing and deployment progression.
**Costs:** a hosted model needs network/API access and may incur cost; hosted inference raises privacy requirements; GitHub-hosted builds do not replace local debugging; SQLite is not designed for eventual multi-user scale.

## Alternatives postponed
- Docker Desktop with multiple always-running local services.
- Running a large language model locally on 8 GB RAM.
- PostgreSQL/Redis/message queues, Kubernetes and Terraform before a demonstrated need.
- Multiple collaborating AI agents before a single validated orchestrator works.

## Revisit when
Real data size or concurrency exceeds bounded local operation; application gains authenticated multi-user access; remote deployment or the evaluation suite proves a different design is necessary.
