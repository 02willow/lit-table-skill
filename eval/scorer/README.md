# eval/scorer
- `score.py` — tier-1 deterministic metrics from RUBRIC §2: M0 `valid`, M1 quote match (norm + rapidfuzz
  partial_ratio ≥ 90, ≥ 8 words, quote must come from that row's paper), UCR, M2 MER + fabricated-author rate,
  M3 NFR. Evaluation type **real_gt**. Falls back to `table.md` when `table.json` is missing/broken (valid=0).
  `python score.py --runs <run dir> --out scores.jsonl` (or `harness/report_batch.py --tag <tag>`).
- `judge.py` — tier-2 LLM-judge interface (J1 cell support, J2/J3 table grades, blinding). Not run in round 1.
- `tests/` — `pytest -q tests` (11 tests).

Interpretation choices (flag for review):
- "Not reported" / "N/A" / "unknown" / "not specified" values count as empty cells.
- open mode: Title/Authors/Year/arXiv-ID-like columns are excluded from C (they are row fields); C clipped to 3–6.
- year counts as correct if within ±1 of the first arXiv version year (approximation of "arXiv year or venue year ±1";
  venue years are not in gold).
- M4 CAR (column alignment recall) is **not implemented** yet (needs sentence-transformers; deferred to round 2).
