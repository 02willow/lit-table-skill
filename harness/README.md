# harness/ — running `lit-table` conditions on DeepSeek

## Decision (round 1, 2026-11-25)
| option | outcome | decision |
|---|---|---|
| Claude Code + DeepSeek Anthropic endpoint | **Works on Venus.** Claude Code 2.1.332 ships a native linux-x64 binary (npm `@anthropic-ai/claude-code-linux-x64`), so the old node v8 / glibc 2.17 on tlinux 2.2 is irrelevant. Skills load from `.claude/skills/`, the `Skill` tool call is visible in `stream-json`, `--max-turns` is enforced. | **Primary harness** |
| OpenCode | not tried — not needed | fallback only |
| self-built minimal harness | not built | fallback only |
| Codex CLI + DeepSeek (MC5) | **Works** with Codex 0.172.0 (local npm install under the session dir; the user's global 0.149.1 and `~/.codex` were not touched). Isolated `CODEX_HOME`, DeepSeek `models.json` from the official integration page, `wire_api="responses"`, `env_key="DEEPSEEK_API_KEY"` (key only in env), `web_search="disabled"`. A hello skill in `.agents/skills/` was discovered and executed. | Second agent for round 2; runner not written yet |

Model: `deepseek-flash` (DeepSeek-V4.1-Flash-1017), **non-thinking** for every condition (forced by the proxy:
`thinking: {type: disabled}`), as VALIDATION_PLAN prefers; no evidence so far that a different model is needed.

## How a run works (`run_condition.py`)
1. Fresh dir `<runs>/<tag>/<condition>/<task>_r<rep>/work` with only `papers/<id>.txt` (fulltext setting) and an
   empty `output/`; skill conditions add `.claude/skills/lit-table/` (copied from `skill/…`, tree hash recorded);
   `inject` puts SKILL.md body (frontmatter removed) in front of the request and copies only `scripts/`+`examples/`.
2. Prompt = task `request` + setting note (fulltext: "The full text of each paper is in papers/<arxiv_id>.txt.")
   + RUBRIC §1 output contract. Identical across conditions.
3. `isolate.py` (unprivileged user+mount namespace) binds the work dir to `/tmp/a9_agent/w` and a throwaway HOME to
   `/tmp/a9_agent/home` (same paths in every run), and masks the repo (gold, tasks), all other runs and the key file.
   Verified: inside, the repo and `~/.deepseek_env` read as empty.
4. The agent talks to `proxy.py` on 127.0.0.1 with a dummy token. The proxy adds the real key, forces model and
   non-thinking mode, logs per-request usage (`api.jsonl`), computes CNY from DeepSeek prices (not Claude's USD
   estimate), and refuses calls once a run reaches `MAX_CNY_PER_RUN` (0.60 CNY, same for every condition).
5. Settings: `--max-turns 30`, `--setting-sources project`, `--dangerously-skip-permissions` (sandboxed by 3),
   telemetry/autoupdate off. Network is open (needed for `idonly` and the skill's arXiv metadata script).
6. After the run: key-redaction scan of the whole run dir (`key_hits_redacted`), trace parse (turns, tool calls,
   Skill trigger, skill scripts run), output hashes → `run.json`; batch balance check → `runs/COST_LEDGER.md`.

## Commands (Venus, from `harness/`)
```bash
export A9_TOOLS=<dir with cc/package/claude and venv>  A9_RUNS=<raw run dir outside git>
PY=$A9_TOOLS/venv/bin/python
$PY fetch_papers.py --split dev                       # arXiv PDF -> frozen text, data/MANIFEST.json (version + sha256)
$PY run_condition.py --condition bare --split dev --tasks D01 D02 D03 --reps 1 --tag g1_fulltext
$PY run_condition.py --condition skill_v1 --split dev --tasks all --reps 1 --tag dev_v1
$PY report_batch.py --tag dev_v1                     # tier-1 scores + summary + experiment board (exp_id.txt)
# heldout is locked until v1/v2 are frozen:  ... --split heldout --unlock-heldout
```
`--setting idonly` drops the paper texts (agent must fetch). `--batch-cap-cny` stops launching runs in a batch;
the runner refuses to start when the balance is <= 50.01 CNY.

## Known limitations / TODO for round 2
- `skill_load_tokens` not yet computed (Claude Code returns SKILL.md through the Skill tool result; count it from the
  trace with a tokenizer). Harness overhead per request: system prompt 7,172 chars + tool schemas 31,916 chars,
  identical in all conditions (`first_request` in run.json).
- arXiv throttles PDF downloads (~10 KB/s observed from both Venus and the sandbox); fetching the 116 held-out papers
  will take a few hours — start it early. `fetch_papers.py` resumes and checks Content-Length.
- `run_codex.py` (MC5) still to be written; Codex usage is reported per turn in `turn.completed` events.

## Round 1b changes (2026-11-26)
- **D1**: `MAX_TURNS = 60` for every condition (override only via `A9_MAX_TURNS`, e.g. to reproduce round-1 runs);
  per-run cost ceiling 1.00 CNY. `run.json` now has `delivered` and `turn_cap_no_table`. A run dir created with a
  different `max_turns` is never silently reused (use a new `--tag`).
- **Skill load tokens**: `skill_load_tokens` (SKILL.md body injected by the Skill tool + skill files the agent read),
  `skill_script_output_tokens`, `skill_description_tokens`, `inject_prompt_tokens`; DeepSeek-V4-Flash tokenizer
  (`$A9_TOOLS/models/dsv4flash/tokenizer.json`, hf-mirror). Old runs can be re-parsed: `run_condition.py --reparse <run dirs>`.
- Scorer rubric v1.1 (abstentions, delivered-only UCR, CAR) — see `eval/RUBRIC.md` revision log, `eval/scorer/README.md`.
- Extra worker files (not in git): `$A9_TOOLS/models/minilm/{tokenizer.json,model.onnx}` (sentence-transformers/all-MiniLM-L6-v2
  from hf-mirror, model.onnx sha256 6fd5d72f…6452), `$A9_TOOLS/models/dsv4flash/tokenizer.json` (sha256 8f9f37ca…33cf);
  venv adds tokenizers 0.20.3 and onnxruntime 1.16.3 (binary wheels; tokenizers 0.21 needs a Rust build on py3.8).

## Held-out batch (G3) — for Nova
Preconditions (enforced by `run_heldout.sh check`): v1 **and v2** frozen in `skill/FROZEN.md` with matching hashes,
leak check PASS on both, all held-out paper texts present in this repo's `data/` (116 papers; `data/MANIFEST.json`).
v2 does not exist yet, so the script currently stops at the check — by design.

```bash
cd <repo>/harness
export A9_TOOLS=<dir with cc/package/claude, venv, models>  A9_RUNS=<raw runs dir, outside git>
bash run_heldout.sh check        # freeze/leak/data/balance/peak-hour checks only, no API spend
bash run_heldout.sh bare         # 30 tasks x 3 reps  (batch cap 16 CNY)
bash run_heldout.sh skill_v2     # 30 x 3            (14 CNY)
bash run_heldout.sh skill_v1     # 30 x 2            (9 CNY)
bash run_heldout.sh inject       # 30 x 2            (9 CNY)
bash run_heldout.sh score        # tier-1 scores + summary + experiment board
```
- Every phase is resumable (finished runs skipped); `A9_JOBS` (default 4) sets parallel agents, `A9_TAG` the batch tag.
- Run off-peak (weekday 18:00–09:00, 12:00–14:00, weekends); `check` prints a warning in peak hours.
- `run_condition.py` refuses to start below 50.01 CNY balance and writes before/after balances to `runs/COST_LEDGER.md`.
- Raw traces stay in `$A9_RUNS`; copy `run.json`, `scores.jsonl`, `summary.json`, `index.jsonl`, `exp_id.txt` into
  `runs/<tag>/` for git (see `runs/README.md`).
- Paper text: `run_condition.py` reads `data/papers_txt/` of the repo it runs from. If held-out texts were fetched into a
  different checkout (Nova's `a9h/repo/data`), point both at the same data or copy `papers_txt/` + `MANIFEST.json`.
- Codex (C4) runner is not written yet; held-out Codex runs are a separate step on MC5.

## Is `max_turns` visible to the model? (answer for A10 / E2, 2026-11-26)
**No — on the evidence available, the turn limit is not part of anything the model receives.**
- Probe: two bare runs on D06 with `--max-turns 3` and `--max-turns 5` (`runs/probe_turns3`, `runs/probe_turns5`, request
  bodies saved with `--dump-requests`). The first and the last `/v1/messages` request of both runs have byte-identical
  `system` and `tools`; the only top-level difference is `metadata.user_id` (random device/session ids). No message
  in either run mentions a turn limit, remaining turns or "max turns".
- Existing traces (bare@30, bare@60): the only turn-limit text is in Claude Code's own final `result` event
  ("Reached maximum number of turns (30)"), which is written to stdout after the loop stops and is never sent to the model.
- Limitation: this is black-box evidence from one Claude Code version (2.1.332) and short probes; Claude Code could
  in principle inject a reminder near the limit in longer runs. The @30 dev runs that hit the cap show no such message
  in their traces, which covers the "near the limit" case for 30.

**Can @15/@30 be obtained by truncating @60 runs?** Mechanically yes (same prompts, the model cannot see T, and the
run is stopped exactly after T responses), but it is **not statistically equivalent to independent runs** — a truncated
@30 shares the trajectory, the sampling noise and the cache state of the @60 run, so B@30 and B@60 would no longer be
independent samples. Dev check (descriptive, 8 tasks, 1 rep, turn of first saved table estimated from traces):
truncating bare@60 at 30 turns would give 7/8 delivered, while independent bare@30 runs delivered 5/8. With n = 8 this
difference is within run-to-run noise, so it does not show truncation is biased, but it also does not show equivalence.
**Default kept as in Aria's plan: E2 uses independent runs.** As a free by-product every run now records:
`table_turn_exact` (turns completed when `output/table.json` first existed and parsed, checked by the proxy before every
model request) and `snapshots/t15`, `snapshots/t30` (copy of `output/` after exactly 15 / 30 responses). The @60 runs
therefore also yield an exact truncated pseudo-curve that can be compared with the independent @15/@30 runs (A10 check)
or used as the §D downgrade if budget runs short.
- Turn counting: Claude Code `num_turns` = main-loop `/v1/messages` requests + 1 (verified on probes); `count_tokens`
  calls are excluded. The proxy logic was tested offline with a stubbed upstream (turn counter, table detection,
  snapshots at 15/30).

## Data directories (held-out)
- Nova fetches held-out papers into **her own checkout** (`…/ecc855b1-…/a9h/repo/data`) with `fetch_papers.py`; I do
  not read from or write into it while the fetch runs.
- All scripts read paper texts from `$A9_DATA/papers_txt` (default `<repo>/data`): `run_condition.py` (agent inputs),
  `score.py` (quote matching), `strict_scr.py`, `abstention_check.py`, `fetch_papers.py` (writes there).
- After Nova's fetch is complete, build one **read-only merged dir** for all held-out runs:
  ```bash
  python harness/merge_data.py --src <nova>/a9h/repo/data --src <cole>/a9/repo/data --dst <cwd>/a9/data_merged
  export A9_DATA=<cwd>/a9/data_merged
  ```
  `merge_data.py` refuses to run while `.part` downloads exist, verifies every text against its manifest sha256,
  refuses conflicting versions of the same arXiv id, hard-links instead of copying, never writes to a source, and exits
  non-zero if any held-out (or dev) paper is missing. `run_heldout.sh check` re-verifies hashes in `$A9_DATA`.
- Commit `data_merged/MANIFEST.json` as `data/MANIFEST.json` (texts stay out of git).

## Codex (C4) on MC5
`harness/codex/run_codex.py` (see its docstring). Setup on MC5, using the session-local install from round 1
(`<cwd>/a9/tools/npm/node_modules/.bin/codex` = 0.172.0, node v22.23.5 under `<cwd>/a9/tools/node`):
```bash
export PATH=<cwd>/a9/tools/node/bin:$PATH A9_CODEX=<cwd>/a9/tools/npm/node_modules/.bin/codex A9_RUNS=<cwd>/a9/runs_codex
python3 harness/codex/run_codex.py --condition bare     --split dev --tasks D01 --reps 1 --tag cx_smoke --repo <repo>
python3 harness/codex/run_codex.py --condition skill_v2 --split dev --tasks D01 --reps 1 --tag cx_smoke --repo <repo>
# held-out (after the Claude Code batch):  --split heldout --tasks all --unlock-heldout --tag cx_ho
```
Needs `<repo>/data/papers_txt` (or copy the merged data dir there) and `~/.deepseek_env` on MC5. Each run gets a fresh
`CODEX_HOME` and temp work dir; the user's `~/.codex` and global codex 0.149.1 are not used. Prompt text (request +
full-text note + output contract) is byte-identical to the Claude Code runner (checked). Differences that must be
reported: Codex has no "thinking off" — `model_reasoning_effort="low"`; turns are counted from Codex JSON events
(`item.completed` of agent messages / commands / file changes) and the runner kills the process at 60; no namespace
isolation on macOS (the temp dir contains no gold/tasks, Codex sandbox `workspace-write`). **Status: written and
statically checked, not yet executed — MC5 was offline for the whole round (2026-11-26 00:53–01:20).**
