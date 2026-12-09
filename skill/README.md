# skill/ — the two frozen versions of `lit-table`

Both versions are **frozen** (do not edit a frozen directory; the tree hash appears in every `run.json` as
`skill_hash`, and `python eval/verify_frozen.py` exits 1 on any mismatch). Hashes, freeze times and the leak-check
result are in `FROZEN.md`; the v1 → v2 change list with the dev evidence behind each change is in
`CHANGELOG_v1_to_v2.md`.

| version | path | tree hash | frozen | leak check | role |
|---|---|---|---|---|---|
| v1 | `lit-table/` | `65b771e95a12ab50` | 2026-11-26, after RUBRIC v1.1 (D2), before any held-out contact | PASS (`eval/leak_check.txt`) | first version, written from `eval/TASKS_SPEC.md` + rubric only |
| v2 | `v2/lit-table/` | `85c82adfe84ef339` | 2026-11-26 01:15, after dev validation, before any held-out contact | PASS (`eval/leak_check.txt`, 8 files, 0 hits) | eval-driven revision from dev failure analysis |

Each version is an Agent Skills folder: `SKILL.md` (name/description frontmatter + procedure),
`scripts/arxiv_meta.py` (arXiv API metadata, stdlib only), `scripts/verify_table.py` (re-checks quotes, metadata and
numbers, stdlib only), `examples/example_table.json` (arXiv:1706.03762, not in any task).

Notes
- The round-1 dev runs (`runs/dev_v1`) used tree hash `3226982d1c8a9025`. The only difference from frozen v1 is one
  example column name, "Training data" → "Training corpus" in `examples/example_table.json` (a leak-check false
  positive on a generic held-out column name); `SKILL.md` and both scripts are byte-identical. Held-out v1 runs use the
  frozen hash.
- v2 was validated on the same hash it is frozen at: all 8 `runs/dev_v2/run.json` report `85c82adfe84ef339`.
  `runs/dev_v2_rc1` is an earlier candidate (different hash, not frozen), kept as the evidence for change #7.
- Token cost (DeepSeek-V4-Flash tokenizer): v1 name + description 59 tokens, `SKILL.md` body 782; v2 description
  unchanged (59 tokens), measured `skill_load_tokens` per v2 dev run 1,873 mean.
- `SKILL.md` calls its scripts as `python3 .claude/skills/lit-table/scripts/...`. Under Codex or OpenCode, install the
  folder where that agent discovers project skills and adapt `.claude/skills` paths to that folder for new installations; paths are not automatically rewritten (our Codex runs used
  `.agents/skills/lit-table/`, copied unmodified by the harness).
- Leak check: `python eval/leak_check.py skill/lit-table` (and `skill/v2/lit-table`) → PASS, 0 hits.