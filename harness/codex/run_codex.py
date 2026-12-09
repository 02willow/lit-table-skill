#!/usr/bin/env python3
"""Codex CLI + DeepSeek runner (C4 second agent), for MC5 (macOS). Mirrors harness/run_condition.py semantics.

python3 run_codex.py --condition {bare,skill_v2,skill_v1} --split dev --tasks D01 --reps 1 --tag cx_smoke \
    [--repo <a9_skill checkout>] [--codex <path to codex>] [--max-turns 60]

- Uses a session-local Codex (npm @openai/codex 0.172.0 under $A9_TOOLS/npm) and a private CODEX_HOME per run;
  the user's global codex and ~/.codex are never touched.
- Provider: DeepSeek Responses API (wire_api="responses"), model deepseek-flash, reasoning effort "low"
  (closest to the Claude-Code non-thinking setting; Codex has no 'off'), web_search disabled.
- Key only via env var DEEPSEEK_API_KEY of the codex child process (read from ~/.deepseek_env); never written to
  config, trace, or run.json. Every run dir is scanned for the key afterwards.
- Skill conditions copy the skill to <work>/.agents/skills/lit-table/ (Codex discovers project skills there).
  Trigger = trace shows the SKILL.md being read.
- Turns: Codex exec has no --max-turns. We count model responses (one per command/tool round) from the JSON event
  stream and stop the process after max_turns responses -> status error_max_turns. Same 'turn' notion as Claude Code's
  num_turns is approximate (documented in README).
- Usage and cost: from turn.completed usage (input_tokens incl. cached_input_tokens, output_tokens incl. reasoning).
Isolation: no namespace sandbox on macOS; each run gets a fresh temp dir holding only papers/, output/ and the
skill; gold and tasks are not copied there. Codex sandbox = workspace-write (no write access outside the run dir).
"""
import argparse, json, os, re, shutil, subprocess, sys, time, pathlib, hashlib, datetime, tempfile, urllib.request, signal

HERE = pathlib.Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--condition", required=True, choices=["bare", "skill_v1", "skill_v2"])
ap.add_argument("--split", default="dev", choices=["dev", "heldout"]); ap.add_argument("--tasks", nargs="+", default=["all"])
ap.add_argument("--reps", type=int, default=1); ap.add_argument("--tag", default="cx")
ap.add_argument("--repo", default=str(HERE.parents[1])); ap.add_argument("--codex", default=os.environ.get("A9_CODEX", ""))
ap.add_argument("--runs", default=os.environ.get("A9_RUNS", str(HERE.parents[2] / "runs_codex")))
ap.add_argument("--max-turns", type=int, default=60); ap.add_argument("--timeout", type=int, default=1800)
ap.add_argument("--effort", default="low"); ap.add_argument("--max-cny-run", type=float, default=1.0)
ap.add_argument("--batch-cap-cny", type=float, default=2.0); ap.add_argument("--unlock-heldout", action="store_true")
a = ap.parse_args()
REPO = pathlib.Path(a.repo).resolve(); RUNS = pathlib.Path(a.runs).resolve()
PRICE = {"hit": 0.02, "miss": 1.0, "out": 4.0}
CONTRACT = ('\n\nSave the final table to `output/table.json` with this structure: `{"columns": [..], "rows": '
 '[{"arxiv_id": "...", "title": "...", "authors": ["..."], "year": 2020, "cells": {"<column>": {"value": "...", '
 '"evidence": [{"quote": "<verbatim text from the paper>"}]}}}]}`. Every cell needs at least one verbatim quote '
 'from that paper as its source. Also save a readable `output/table.md`.')
NOTE = "\n\nThe full text of each paper is in `papers/<arxiv_id>.txt`."

def key():
    return re.search(r'DEEPSEEK_API_KEY\s*=\s*["\']?([^"\'\s]+)', open(os.path.expanduser("~/.deepseek_env")).read()).group(1)
def peak():
    n = datetime.datetime.utcnow() + datetime.timedelta(hours=8)
    return n.weekday() < 5 and (9 <= n.hour < 12 or 14 <= n.hour < 18)
def cost(hit, miss, out): return (2 if peak() else 1) * (hit * PRICE["hit"] + miss * PRICE["miss"] + out * PRICE["out"]) / 1e6
def balance():
    r = urllib.request.Request("https://api.deepseek.com/user/balance", headers={"Authorization": "Bearer " + key()})
    return float(json.load(urllib.request.urlopen(r, timeout=30))["balance_infos"][0]["total_balance"])
def tree_hash(d):
    return hashlib.sha256(b"".join(str(f.relative_to(d)).encode() + f.read_bytes() for f in sorted(d.rglob("*"))
                                   if f.is_file() and "__pycache__" not in str(f))).hexdigest()[:16]
def skill_dir(c): return {"skill_v1": REPO / "skill/lit-table", "skill_v2": REPO / "skill/v2/lit-table"}.get(c)

def codex_home(base):
    h = base / "codex_home"; h.mkdir()
    shutil.copy(HERE / "models.deepseek-flash.json", h / "models.json")
    (h / "config.toml").write_text(f'''model = "deepseek-flash"
model_provider = "deepseek"
model_reasoning_effort = "{a.effort}"
web_search = "disabled"
suppress_unstable_features_warning = true
model_catalog_json = "{h / 'models.json'}"
[model_providers.deepseek]
name = "deepseek"
base_url = "https://api.deepseek.com/"
wire_api = "responses"
env_key = "DEEPSEEK_API_KEY"
''')
    return h

def run_one(tid, rep):
    task = json.loads((REPO / "eval/tasks" / ("dev" if tid[0] == "D" else "heldout") / (tid + ".json")).read_text())
    rid = "%s__cx_%s__%s__r%d" % (a.tag, a.condition, tid, rep); rd = RUNS / a.tag / ("cx_" + a.condition) / ("%s_r%d" % (tid, rep))
    if (rd / "run.json").exists(): print("skip", rid); return json.loads((rd / "run.json").read_text())
    if rd.exists(): shutil.rmtree(rd)
    rd.mkdir(parents=True); base = pathlib.Path(tempfile.mkdtemp(prefix="a9cx_")); w = base / "w"
    (w / "output").mkdir(parents=True); (w / "papers").mkdir()
    for p in task["papers"]:
        shutil.copy(REPO / "data/papers_txt" / (p["arxiv_id"].replace("/", "_") + ".txt"), w / "papers")
    sd = skill_dir(a.condition); sh = None
    if sd: sh = tree_hash(sd); shutil.copytree(sd, w / ".agents/skills/lit-table", ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run(["git", "init", "-q"], cwd=w)
    h = codex_home(base); prompt = task["request"] + NOTE + CONTRACT
    env = {"PATH": os.environ["PATH"], "HOME": str(base), "CODEX_HOME": str(h), "DEEPSEEK_API_KEY": key(), "LANG": "en_US.UTF-8"}
    cmd = [a.codex, "exec", "--json", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(w), prompt]
    t0 = time.time(); status = "ok"; turns = 0; usage = {"input_tokens": 0, "cached_input_tokens": 0, "output_tokens": 0, "reasoning_output_tokens": 0}
    tool = {}; triggered = False; scripts = []; table_turn = None
    with open(rd / "trace.jsonl", "w") as tf, open(rd / "stderr.txt", "w") as ef:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=ef, stdin=subprocess.DEVNULL, env=env, text=True, start_new_session=True)
        try:
            for line in p.stdout:
                tf.write(line)
                try: e = json.loads(line)
                except ValueError: continue
                it = e.get("item") or {}
                if e.get("type") == "item.completed":
                    if it.get("type") in ("agent_message", "command_execution", "file_change", "mcp_tool_call", "reasoning") and it.get("type") != "reasoning":
                        turns += 1
                        if table_turn is None and (w / "output/table.json").exists():
                            try: json.load(open(w / "output/table.json")); table_turn = turns
                            except Exception: pass
                    k = it.get("type"); tool[k] = tool.get(k, 0) + 1
                    c = it.get("command") or ""
                    if "skills/lit-table/SKILL.md" in c: triggered = True
                    for f in re.findall(r"skills/lit-table/(scripts/[\w.]+)", c): scripts.append(f)
                if e.get("type") == "turn.completed":
                    for k in usage: usage[k] += (e.get("usage") or {}).get(k, 0)
                miss = usage["input_tokens"] - usage["cached_input_tokens"]
                if turns >= a.max_turns: status = "error_max_turns"; break
                if time.time() - t0 > a.timeout: status = "timeout"; break
        finally:
            if p.poll() is None: os.killpg(p.pid, signal.SIGTERM); time.sleep(2)
            if p.poll() is None: os.killpg(p.pid, signal.SIGKILL)
            p.wait()
    if status == "ok" and p.returncode != 0: status = "exit_%d" % p.returncode
    t1 = time.time(); miss = usage["input_tokens"] - usage["cached_input_tokens"]
    # usage from turn.completed is missing when the process is killed mid-turn; flag it
    usage_complete = status == "ok"
    out_dir = rd / "work/output"; out_dir.mkdir(parents=True)
    for f in (w / "output").glob("*"):
        if f.is_file(): shutil.copy(f, out_dir / f.name)
    files = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in out_dir.glob("*")}
    k = key().encode(); hits = 0
    for f in rd.rglob("*"):
        if f.is_file() and k in f.read_bytes(): hits += 1; f.write_bytes(f.read_bytes().replace(k, b"[REDACTED]"))
    shutil.rmtree(base, ignore_errors=True)
    ver = subprocess.run([a.codex, "--version"], capture_output=True, text=True).stdout.strip()
    r = dict(run_id=rid, condition="cx_" + a.condition, task_id=tid, rep=rep, setting="fulltext", harness=ver, model="deepseek-flash",
             thinking_mode="reasoning_effort=" + a.effort, max_turns=a.max_turns, skill_hash=sh, start=t0, end=t1, wall_clock_s=round(t1 - t0, 1),
             exit_code=p.returncode, exit_status=status, num_turns=turns, input_tokens_cache_hit=usage["cached_input_tokens"],
             input_tokens_cache_miss=miss, output_tokens=usage["output_tokens"], reasoning_output_tokens=usage["reasoning_output_tokens"],
             cost_cny=round(cost(usage["cached_input_tokens"], miss, usage["output_tokens"]), 5), usage_complete=usage_complete, peak=peak(),
             skill_triggered=triggered, scripts_run=scripts, tool_calls=tool, output_files=files, delivered="table.json" in files,
             turn_cap_no_table=(status == "error_max_turns" and "table.json" not in files), table_turn_exact=table_turn, key_hits_redacted=hits)
    (rd / "run.json").write_text(json.dumps(r, indent=1))
    print(rid, status, "turns", turns, "table" if r["delivered"] else "NO_TABLE", "cny %.4f" % r["cost_cny"], "%.0fs" % (t1 - t0), "skill", triggered, flush=True)
    return r

if __name__ == "__main__":
    if a.split == "heldout" and not a.unlock_heldout: sys.exit("heldout locked")
    assert a.codex and os.access(a.codex, os.X_OK), "set --codex or A9_CODEX to the session-local codex binary"
    tids = sorted(f.stem for f in (REPO / "eval/tasks" / a.split).glob("*.json")) if a.tasks == ["all"] else a.tasks
    b0 = balance()
    if b0 <= 50.01: sys.exit("balance alarm line reached: %.2f" % b0)
    res, spent = [], 0.0
    for rep in range(1, a.reps + 1):
        for t in tids:
            if spent >= a.batch_cap_cny: print("batch cap reached"); break
            r = run_one(t, rep); res.append(r); spent += r["cost_cny"]
    time.sleep(20); b1 = balance()
    (RUNS / a.tag).mkdir(parents=True, exist_ok=True)
    with open(RUNS / a.tag / "index.jsonl", "a") as f:
        for r in res: f.write(json.dumps(r) + "\n")
    with open(RUNS / a.tag / "balance.log", "a") as f:
        f.write("%s %s before %.2f after %.2f est %.4f\n" % (datetime.datetime.now().isoformat(timespec="seconds"), a.condition, b0, b1, spent))
    print("batch: %d runs, est %.4f CNY, balance %.2f -> %.2f" % (len(res), spent, b0, b1))
