# Analytz AI — Legacy implementation audit

**Source:** User-provided `Analytz.zip` (original prototype). Reviewed 23 December 2026. The legacy ZIP should stay outside the public repository.

## What the prototype contains
- Streamlit user interface (`app.py`) with CSV/XLSX uploader, data preview and query input.
- `utils/file_loader.py`: pandas CSV and Excel reading with UTF-8/Latin-1 fallback.
- `utils/preprocessor.py`: automatic column cleaning, row/duplicate deletion, date coercion and null filling.
- `agent/query_agent.py`, `query_parser.py`, `sql_generator.py`: separate keyword/rule-based SQL generation paths.
- `agent/query_executor.py`: SQL execution using `pandasql`.
- `agent/ml_module.py`, `anomaly_handler.py`: simple linear-regression forecasting and Z-score/IQR detection.
- `visuals/chart_engine.py` and `summary_generator.py`: charts and statistics.
- `agent/feedback.py`: plaintext feedback logging.

## Verified problems and how we will fix them
| Finding | Evidence in legacy source | Risk | Fix milestone |
|---|---|---|---|
| Uploaded data immediately modified | `app.py` calls `clean_dataframe(df)` before displaying report | Original quality issues hidden | M01/M02/M04 |
| Missing numeric values replaced with zero | `preprocessor.py`: `fillna(0)` | False observations/statistics | M03 |
| Missing text converted to string | `preprocessor.py`: `astype(str)` | Real nulls become `"nan"` strings | M03 |
| Duplicates deleted without approval | `preprocessor.py`: `drop_duplicates()` | Legitimate records could be removed | M03 |
| Dates coerced silently | `preprocessor.py`: `pd.to_datetime(..., errors='coerce')` | Invalid dates become missing | M02/M03 |
| Columns dropped/renamed automatically | `preprocessor.py`: unnamed columns removed and names normalised | Collisions or loss of data | M01/M03 |
| No version history or undo | Entire Streamlit workflow; no persistent derived-version store | No recovery or provenance | M04 |
| Keyword rules are not an agentic planner | `query_agent.py` selects actions using keyword presence | Misunderstanding and brittle follow-ups | M05 |
| Competing SQL generators and arbitrary fallbacks | Multiple `generate_sql` definitions; selection falls back to first column | Wrong answers and unsafe identifiers | M06 |
| Unrestricted SQL execution design | `query_executor.py` forwards SQL to `pandasql` without a policy layer | Insufficient separation/limits | M06 |
| Forecast validation is missing | `ml_module.py` fits one `LinearRegression` on ordinal dates | No holdout, baseline or uncertainty estimate | M09 |
| Outlier edge-case policy is absent | `anomaly_handler.py` directly uses `zscore` and IQR | Constant/small columns may be misleading | M09 |
| Chart choice depends on column count | `chart_engine.py` branches on `df.shape[1]` | Charts can misrepresent semantics | M06 |
| Plaintext feedback capture | `feedback.py` appends prompts and interpretations to local file | Privacy and retention risk | M08/M11 |
| Poor reproducibility | `requirements.txt` includes standard-library `sqlite3`, `base64`; no lockfile/tests/CI in ZIP | Environment breakage and regressions | M00 |
| MCP and RAG not implemented in archive | No corresponding protocol/client/retrieval implementation found | Feature claims would be inaccurate | M10 |

## Implementation rules
Preserve raw upload bytes; profile before cleaning; use typed transformations with preview and approval; execute only whitelisted operations; verify analytics against known answers; add regression tests for every legacy bug that is fixed. Keep the README honest about which features are merely planned.

**Status:** Audit complete, fixes not yet implemented unless their target milestone has demonstrable code and passing tests.
