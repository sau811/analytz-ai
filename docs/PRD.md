# Analytz AI — Product Requirements Document (PRD)

**Status:** Requirements baseline for rebuild (not shipped functionality)  
**Version:** 0.1 (23 December 2026)  
**Product:** Analytz AI, an explainable, prompt-driven data-preparation and analytics tool.

## 1. Problem and users
Data analysts waste effort on repeated data inspection, cleansing, and reporting. Blind "auto-cleaning" can silently change business meaning and cannot be trusted. The primary user is a data analyst working with small- to medium-sized tabular datasets. Initially this is a *single-user portfolio demo*, not an enterprise hosted product.

## 2. End-to-end user journey
1. Upload CSV or XLSX; verify file, size and sheet; preserve original bytes and checksum.
2. Receive profile (schema, missing values, duplicates, potential quality problems) **before** any mutation.
3. Enter a plain-English request or choose an explicit transformation.
4. Agent proposes typed, validated operations; user reviews a preview of changes and approves material transformations.
5. Deterministic Python tools execute changes against a derived version; log parameters, counts and checksums.
6. User asks follow-up analytical questions on a named dataset version, sees tables, evidence-linked summaries and charts.
7. User can undo/switch versions and export the selected dataset and report.

## 3. Functional requirements and acceptance criteria
| ID | Requirement | Acceptance criterion | Target |
|---|---|---|---|
| FR-01 | CSV/XLSX ingestion | Valid input loads; empty, malformed or oversized uploads return clear errors | M01 |
| FR-02 | Immutable original | SHA-256 of uploaded original remains unchanged after all operations | M01/M04 |
| FR-03 | Data profiling | Report row/column counts, types, nulls, duplicate candidates without modifying input | M02 |
| FR-04 | Safe preprocessing | Missing-value, date, text and duplicate strategies are explicit; preview before applying | M03 |
| FR-05 | Version history/undo | Every saved transformation has parent, parameters, timestamp, checksum; previous version restorable | M04 |
| FR-06 | English-language commands | Natural language mapped to a validated tool plan; unsupported/ambiguous requests clarified | M05 |
| FR-07 | Multi-step tool use | Each operation checked against allowed tools; failure does not corrupt current version | M05 |
| FR-08 | Analytics | Read-only SQL and verified aggregations; no arbitrary shell/Python execution | M06 |
| FR-09 | Outputs | Human-readable summary, table, interactive chart and CSV/XLSX export reflect selected version | M06 |
| FR-10 | Website | Minimal React/TypeScript interface supports upload, preview, approval, prompt and export | M07 |
| FR-11 | Engineering delivery | Tests, formatting, lint, typing, CI and deployment/demo documentation | M00/M08 |
| FR-12 | ML/retrieval/integration | Forecasting, anomaly detection, RAG, MCP added only with verified use cases | M09/M10 |

## 4. Product principles / business rules
- **No silent mutation:** do not auto-fill numeric nulls with zero, remove duplicates, or coerce invalid dates without an explicit policy and audit record.
- **Preserve missingness:** text cleanup must not convert actual missing values to literal `"nan"`.
- **Original is read-only:** maintain original upload separately from derived data.
- **LLM is an untrusted planner:** only schema-validated, whitelisted tool calls may execute.
- **Evidence over storytelling:** summaries explain the exact calculations and note uncertainty. Correlation is not causation.
- **Data privacy:** do not commit user uploads, API keys or raw prompt logs. Limit what external model providers receive.
- **Transparency:** differentiate planned from implemented features in GitHub README.

## 5. Non-functional requirements
- Development must run within an 8 GB RAM Windows laptop for bounded datasets; hosted inference and remote container builds as needed.
- Define upload limit and memory/time budgets before accepting public files (starting candidate: 10 MB, to validate in M01).
- Automated tests for both happy and negative paths; formatting/lint/type-check gates in GitHub Actions.
- Reproducible dependency set in `pyproject.toml` and `uv.lock`.
- Accessible error messages, clear progress feedback and no hidden destructive operations.

## 6. First release scope and exclusions
**Target date:** 15 January 2027 (ambitious first demo goal, not production-readiness guarantee). Include bounded CSV/XLSX, profile, reversible cleaning, prompt-driven plan/approval, basic analysis/charts/export, minimal UI and demonstrable CI/deploy. Defer enterprise multi-user auth, massive files, database integrations, Kubernetes, Terraform, sophisticated forecasting, RAG and MCP until justified and tested.

## 7. Definition of done
A feature is done only when code exists and runs, tests and negative cases pass, documentation matches behaviour, no secrets/input data are leaked, relevant Git commits are pushed, and CI is green.

## 8. Traceability
Project tasks and milestones are tracked in the editable Google Sheets Analytz AI tracker. GitHub Issues track active implementation tasks and defects. See `docs/LEGACY_AUDIT.md` for confirmed problems in the original code.
