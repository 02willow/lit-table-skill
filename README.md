# lit-table: an Agent Skill for evidence-backed literature tables, and an honest test of whether it helps

> README for the GitHub release (CUHK-Shenzhen CSC5051/CSC6052/MDS5110 NLP, Fall 2026, final project, Track A brief A9).

**Environment.** All Claude Code conditions had the same 16 discoverable background skills; `bare` means no added `lit-table`. See `analysis/BACKGROUND_SKILLS.md`.

**Question.** With the same model and the same turn budget, does a small Agent Skill make a coding agent's literature
comparison tables better sourced, with every cell backed by a verbatim quote from its own paper?

**Headline.** The registered quality claim was not met; efficiency improved in this setting. On 30 held-out tasks (Claude Code 2.1.332 + `deepseek-flash`,
420 scored runs; independent analysis unit: 30 tasks):

- The bare agent was already well sourced when it delivered a table (unsupported cell rate 0.048). The skill's
  reduction over all runs (0.117 → 0.013) missed the pre-registered margin, and an LLM judge rated the skill's tables
  as less useful (4.66 → 4.21 out of 5).
- At the same 60-turn budget the skill used **0.67× the turns and 0.58× the cost** of the bare agent.
- With **30 turns, 30/30 skill runs delivered a table vs 21/30 bare runs** (exact McNemar p = 0.0039).
- Putting the same text directly in the prompt was equivalent on UCR only; judged strict support was higher by 0.064 (exploratory).

This release contains the skill, evaluation code, and experiment records.

## Install the skill

The skill is the folder `skill/v2/lit-table/` (`SKILL.md`, `scripts/arxiv_meta.py`, `scripts/verify_table.py`,
`examples/example_table.json`). The scripts need only Python ≥ 3.8 and the standard library. `arxiv_meta.py` calls the
public arXiv API.

| agent | project scope | user scope |
|---|---|---|
| Claude Code | `.claude/skills/lit-table/` | `~/.claude/skills/lit-table/` |
| Codex CLI | `.agents/skills/lit-table/` | version-dependent; check your `codex` release's skill docs. Project scope is what our Codex runs used. |
| OpenCode | `.opencode/skills/lit-table/` (also reads `.claude/skills` and `.agents/skills`) | `~/.config/opencode/skills/lit-table/` |

```bash
# from your project root
mkdir -p .claude/skills && cp -r <this repo>/skill/v2/lit-table .claude/skills/   # Claude Code
mkdir -p .agents/skills && cp -r <this repo>/skill/v2/lit-table .agents/skills/   # Codex / OpenCode
```

**Path note.** `SKILL.md` calls the scripts as `python3 .claude/skills/lit-table/scripts/...`. Under Codex or
OpenCode, replace `.claude/skills` with the folder you installed into. Our Codex runs used the unmodified v2 tree
(tree hash `85c82adfe84ef339`, copied by the harness without edits) installed at `.agents/skills/lit-table/`, and its instructions still contain `.claude/skills` paths. The recorded Codex agent had to resolve that mismatch; paths are not automatically rewritten. Adapt paths for new installations, and keep the frozen trees unchanged for historical replication.

Then ask in plain words, e.g. *"Make a comparison table of arXiv:1706.03762, arXiv:1810.04805 and
arXiv:2005.14165 with a verbatim quote for every cell."* The output is `output/table.json` plus `output/table.md`.
Check it yourself with:

```bash
python3 .claude/skills/lit-table/scripts/verify_table.py output/table.json --papers papers
```

`skill/lit-table/` is v1, kept for reproducing the v1 condition. Frozen tree hashes: v1 `65b771e95a12ab50`,
v2 `85c82adfe84ef339` (`python eval/verify_frozen.py`).

## When not to use it

These points are measured in one setting only: local full text, 3–5 papers per table, Claude Code + `deepseek-flash`.
Details are in the report, Section 6.

- **Ample budget, and you only care whether each cell has a source.** With 60 turns the bare agent already backs
  about 95% of cells. The skill then mostly saves turns and money.
- **Simple tasks with given columns.** The saving is smallest there (cost ratio 0.63 vs 0.54 on open tasks), and on
  two tasks there was no saving at all.
- **You want rich, descriptive cells.** v2 keeps values short (median 7 words). An LLM judge rated those tables as less
  useful (4.66 → 4.21) and less comparable (4.57 → 4.02).
- **You need method, data or metric details.** The quotes are mostly abstract sentences, so the table rarely answers "which dataset, which metric"; read the paper for those.
- **Year or other metadata columns.** The judge marked 16/27 v2 Year cells as not stating the year (bare: 4/26) — a
  judge-scale count (κ=0.384 against humans), not a human count. Keep the year as a row field.
- **You can keep the instructions in context anyway** (e.g. `AGENTS.md` / `CLAUDE.md`). Pasting the same text into the
  prompt was as good on our primary metric and about 14% cheaper (exploratory).
- **Very tight budgets (15 turns).** The skill still failed to deliver a table in 5 of 30 runs.
- **Outside the tested setting:** many installed skills (routing), papers fetched from the web, more than 5 papers,
  other models.

## Environment and model versions

| component | version |
|---|---|
| agent harness | Claude Code **2.1.332** (npm `@anthropic-ai/claude-code-linux-x64@2.1.332`, native binary) |
| second agent | Codex CLI **0.172.0** (npm `@openai/codex`, node v22.23.5), reasoning effort `low` |
| model | DeepSeek `deepseek-flash` (served as DeepSeek-V4.1-Flash-1017), **thinking disabled**, via DeepSeek's Anthropic-compatible API (Claude Code) and Responses API (Codex) |
| LLM judge | `deepseek-flash`, non-thinking, temperature 0 (human audit: κ=0.384 vs two raters) |
| independent claim check | `deepseek-v4-pro`, one call |
| Python | 3.8.8 on the run machine; `requirements.txt` (pymupdf 1.24.11, rapidfuzz 3.9.7, scipy 1.10.1, numpy, tokenizers 0.20.3, onnxruntime 1.16.3, pytest) |
| run dates | held-out runs 2026-11-26 (UTC+8) |

Set your own key as `DEEPSEEK_API_KEY` in your environment. The harness reads it from `~/.deepseek_env` on the run
machine and **never** writes it to disk inside the repo. Every run directory was scanned for the key afterwards.

## Evaluation inputs

- **Tasks:** `eval/tasks/{heldout,dev}/*.json` (30 held-out, 8 dev). Each task holds the request text (the only text
  the agent sees), the arXiv IDs and the source-table ID.
- **Gold:** `eval/gold/*.gold.json` holds the human reference table, caption and in-text references from
  ArxivDIGESTables (Newman et al., EMNLP 2024; **ODC-BY 1.0**), plus arXiv API metadata. Only the scorer reads it. It is
  redistributed with attribution as ODC-BY requires.
- **Sampling:** `eval/provenance/{sample,pick,build}.py` with seed 20261125, from `tables.jsonl` (sha256 in
  `eval/provenance/tables.jsonl.sha256`). Download:
  `https://huggingface.co/datasets/blnewman/arxivDIGESTables/resolve/main/tables.jsonl`.
- **Paper texts** are not redistributed (arXiv licences vary). Re-create them with
  `python harness/fetch_papers.py --split heldout` (and `--split dev`). This writes `data/papers_txt/` and checks every
  file against the sha256 in `data/MANIFEST.json`. arXiv:1911.11966 has since been withdrawn; we use its v1 text
  (pinned in the manifest).

## Reproduce

```bash
pip install -r requirements.txt
# 1) Recompute every reported number and figure from the committed run records (no API calls)
python3 analysis/scripts/analyze.py && python3 analysis/scripts/make_figures.py   # -> analysis/stats.json, analysis/figures/
python3 analysis/scripts/sensitivity.py                                            # -> analysis/sensitivity.json (appendix)
python3 analysis/scripts/verify_key_numbers.py                                     # key numbers vs stats.json
python3 analysis_extra/reproduce.py                                                # supplementary analyses + checks

# 2) Run scorer unit tests (this is NOT re-scoring historical runs)
cd eval/scorer && python3 -m pytest -q tests && cd -


# 3) Re-run the agents (costs API money; about 35 CNY for the full held-out batch in Nov 2026)
export A9_TOOLS=<dir with claude binary + venv>  A9_RUNS=<raw runs dir outside the repo>  A9_DATA=<data dir with papers_txt>
cd harness
bash run_heldout.sh check        # frozen hashes, leak check, data hashes, balance; no API spend
bash run_heldout.sh bare60       # 30 tasks x 3 runs @60 turns
bash run_heldout.sh skillv2_60   # 30 x 3
bash run_heldout.sh skillv1_60   # 30 x 2
bash run_heldout.sh inject60     # 30 x 2
bash run_heldout.sh score
# budget curve: run_condition.py with A9_MAX_TURNS=15 / 30 for bare and skill_v2 (see harness/README.md)
# Codex: harness/codex/run_codex.py (see its docstring)
```

Run-to-run variation is real: three runs per task in the main comparison. Expect the same direction, not identical
numbers.

Step 1 was checked on a clean `git archive` copy (2026-11-26): `analyze.py` rebuilt `analysis/stats.json` bit-identically from committed files only.

## What is and is not in this repository

**Included:** the harness for both agents; the skill in both frozen versions (`skill/lit-table/`,
`skill/v2/lit-table/`, hashes verifiable with `eval/verify_frozen.py`); the evaluation suite with its task definitions,
rubric and leak check (`eval/`); per-run metadata and a SHA-256 hash of every output file (`runs/**/run.json`,
`scores.jsonl`); the scoring code (`eval/scorer/`); and the analysis behind every reported number (`analysis/`).
It also holds `runs/user_trial/`, one outside user's installation and blind review carried out by following this README
(single person, single session; not held-out evidence).

**Not included:** the generated tables and the raw transcripts. They stayed on the run machine, released after the
held-out batch, and cannot be recovered; the hashes identify those files but do not replace their bytes.

Track A requires a matched-budget comparison to store "the full generation trace so the comparison can be replayed".
That holds only in part: aggregate numbers can be recomputed from the committed scores, but no third party can
re-score an individual cell, or audit a judge rating against the table it graded.

**To rebuild the comparison:** the same harness, turn caps and 30 tasks produce equivalent tables, and the scorer is
deterministic, so a given table always yields the same cell statuses. Expect the same direction, not identical numbers.
See `REPRODUCIBILITY.md`.

## Results table (60 turns, mean of 30 task means)

| | bare | skill v1 | skill v2 | v2 injected |
|---|---|---|---|---|
| delivery rate | 0.922 | 0.967 | 0.989 | 1.000 |
| unsupported cell rate, all runs | 0.117 | 0.035 | 0.013 | 0.006 |
| unsupported cell rate, delivered only | 0.048 | 0.002 | 0.002 | 0.006 |
| strict quote support (LLM judge; human audit κ=0.384) | 0.564 | 0.649 | 0.764 | 0.829 |
| turns | 36.0 | 21.2 | 23.4 | 20.5 |
| cost per run (CNY) | 0.127 | 0.062 | 0.071 | 0.061 |
| skill-load tokens per run | 0 | 1,090 | 1,376 | 174 |
| Codex CLI (second agent), delivery / UCR all runs | 1.000 / 0.015 | – | 0.967 / 0.033 | – |
| Codex CLI (second agent), turns / cost per run (CNY, 28 tasks) | 42.1 / 0.168 | – | 38.0 / 0.145 | – |

Codex rows: one run per task, so no replicate spread; cost on the 28 tasks where both conditions report complete
usage (three runs record zero usage). The Codex rows are not comparable with the Claude Code columns: the two
harnesses count turns differently and the repeats differ, so only within-harness ratios are meaningful. Over delivered
tables the UCR difference is -0.016, and the pre-registered direction was not supported; see the report, Table 6.

## Repository map

`skill/` skill v1 and v2 + changelog · `eval/` tasks, gold, rubric, scorer, leak check · `harness/` runners (Claude Code,
Codex), isolation, proxy · `runs/` per-run records and cost ledger · `analysis/` statistics, figures, findings ·
`paper/` report source + PDF · `poster/` · `analysis_extra/` supplementary analyses · `docs/preregistration/` original claim and validation documents ·
`docs/KNOWN_ISSUES.md` problems that outside use surfaced and v2 does not fix (v3 candidates).

## Licence and acknowledgement

Code and skill: MIT (see `LICENSE`). Task data derives from ArxivDIGESTables (ODC-BY 1.0); please cite
Newman et al. (2024). This work was done as a course project for CUHK-Shenzhen CSC5051/CSC6052/MDS5110 (Fall 2026).
Most of the code, experiments and text were produced by AI agents under the authors' direction (see the AI-use
statement in the report).

## Reading the records

The installation and reproduction guides are in English. Historical protocols, task prompts, model outputs and participant feedback retain their original languages. The external trial included three formally audited cells and six additional checks.
