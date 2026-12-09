# Frozen skill versions

Tree hash = sha256 over (relative path + bytes) of every file in the skill dir, sorted, first 16 hex
(`eval/verify_frozen.py`, same algorithm as `harness/run_condition.py:tree_hash` → `skill_hash` in every run.json).
Check: `python eval/verify_frozen.py` (exit 1 on mismatch). Do not edit a frozen directory.

| version | tree hash | path | frozen | leak check | basis |
|---|---|---|---|---|---|
v1 | `65b771e95a12ab50` | skill/lit-table | 2026-11-26, after RUBRIC v1.1 (D2), before any held-out contact | PASS (eval/leak_check.txt) | Leader decision D3 |
v2 | `85c82adfe84ef339` | skill/v2/lit-table | 2026-11-26 01:15, after dev validation, before any held-out contact | PASS (eval/leak_check.txt, v1+v2, 8 files, 0 hits) | Leader task 2026-11-26 00:43; changes in skill/CHANGELOG_v1_to_v2.md |

Notes
- The round-1 dev runs (`runs/dev_v1`) used tree hash `3226982d1c8a9025`. The only difference to the frozen v1 is the
  example column name "Training data" → "Training corpus" in `examples/example_table.json` (a leak-check false positive
  on a generic held-out column name). SKILL.md and both scripts are byte-identical. Held-out v1 runs use the frozen hash.
- v2: the dev validation batch `runs/dev_v2` ran with exactly the frozen hash `85c82adfe84ef339` (all 8 run.json).
  `runs/dev_v2_rc1` is an earlier candidate (hash differs; not frozen, kept as evidence for change #7).
- Token cost (DeepSeek-V4-Flash tokenizer): v1 name+description 59 tokens, SKILL.md body 782; v2 description unchanged
  (same 59 tokens), measured skill_load_tokens per v2 dev run 1,873 mean.
