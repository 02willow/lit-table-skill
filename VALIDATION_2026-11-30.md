# Validation of the 2026-11-30 revision

- Final report: 10 PDF pages; main text and both statements finish on page 6; references start on page 7. No unresolved references/citations or overfull boxes. Two harmless bibliography underfull-box warnings remain.
- Poster: rebuilt, one A1 portrait page (594 x 841 mm); key wording aligned with the report. Preview regenerated.
- Main headline checker: 0 mismatches against the historical `analysis/stats.json`.
- Frozen skill hashes: v1 `65b771e95a12ab50`, v2 `85c82adfe84ef339`, both verified unchanged.
- Scorer tests: 16 passed. Validation used Python 3.12.13 and RapidFuzz 3.10.1; the original run environment remains documented separately.
- Supplementary reproduction: all 10 entry points/checks passed; 16 numeric/structural checks passed. See `analysis_extra/results/reproduction.json` and `verification.json` for exact environment and step results.
- The supplemental validation used NumPy 2.3.5, SciPy 1.18.1, pandas 3.1.1. Effects and bootstrap intervals agree; minor p-value differences from historical SciPy tie/zero handling are documented. The abstention Holm result is approximately 0.10 under both environments.
- Original run records, data manifest, scorer and both frozen skill trees are byte-identical to the supplied package. Statistical summaries were not regenerated in place or substituted for original observations.
- Paper and poster sources/PDFs are synchronised between the standalone delivery folders and repository.

Remaining author inputs: actual names/IDs, contributions and AI-use details; human judge calibration; public repository URL. Historical generated tables and transcripts remain absent and have not been fabricated. Aggregate recomputation is verified; historical output re-scoring is not claimed.
