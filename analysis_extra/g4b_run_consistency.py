"""G4b — what *can* be checked without transcripts.

The delivery pack contains no run transcripts (only `trace_probe.jsonl`, a per-run summary, and
per-run `run.json` metadata), so the requested "draw 10 runs and read the self-check messages"
audit cannot be performed here. What is possible is a metadata-level consistency audit:

  1. probe `n_tools` / `bash` vs the tool-call histogram stored independently in run.json;
  2. probe turn indices (`first_selfcheck`, `table_write_msgs`) inside [1, num_turns];
  3. `table_write_msgs` non-empty  <=>  run.json `delivered`;
  4. a deterministic 10-run audit sheet (5 bare runs with a self-check + all 5 v2 runs with one)
     listing the exact fields a human needs to confirm the regex heuristic once transcripts exist.

Run joins probe -> run.json on (condition dir, task, rep, max_turns), because `bare` exists at three budgets.
"""
import json, glob
import a9stats as S

TAG2BUD = {"ho_bare_t15": 15, "ho_bare_t30": 30, "ho_bare_t60": 60, "ho_skill_v2_t15": 15,
           "ho_skill_v2_t30": 30, "ho_skill_v2_t60": 60, "ho_skill_v1_t60": 60, "ho_inject_t60": 60}
meta = {}
for p in glob.glob(str(S.HO / "*" / "*" / "*" / "run.json")):
    d = json.load(open(p, encoding="utf-8"))
    meta[(d["condition"], d["task_id"], d["rep"], d["max_turns"])] = d

probe = [json.loads(l) for l in open(S.AD / "trace_probe.jsonl", encoding="utf-8")]
def key(p):
    d, r = p["run"].split("/")
    return (d, r.split("_")[0], int(r.split("_r")[1]), TAG2BUD[p["tag"]])

chk = {"n_probe": len(probe), "joined": 0, "n_tool_mismatch": 0, "bash_mismatch": 0,
       "first_selfcheck_out_of_range": 0, "twm_out_of_range": 0, "twm_vs_delivered_mismatch": 0,
       "examples_mismatch": []}
J = []
for p in probe:
    m = meta.get(key(p))
    if m is None:
        continue
    chk["joined"] += 1
    J.append((p, m))
    tc = m.get("tool_calls") or {}
    tot = sum(tc.values())
    if tot != p["n_tools"]:
        chk["n_tool_mismatch"] += 1
        if len(chk["examples_mismatch"]) < 5:
            chk["examples_mismatch"].append({"run": p["run"], "probe_n_tools": p["n_tools"], "run_json_sum": tot})
    if tc.get("Bash", 0) != p["bash"]:
        chk["bash_mismatch"] += 1
    nt = m.get("num_turns") or 0
    fs = p.get("first_selfcheck")
    if fs is not None and not (1 <= fs <= nt):
        chk["first_selfcheck_out_of_range"] += 1
    twm = p.get("table_write_msgs") or []
    if any(not (1 <= t <= nt) for t in twm):
        chk["twm_out_of_range"] += 1
    if bool(twm) != bool(m.get("delivered")):
        chk["twm_vs_delivered_mismatch"] += 1

def row(p, m):
    return {"run": p["run"], "run_id": m["run_id"], "max_turns": m["max_turns"],
            "selfcheck_msgs": p["selfcheck_msgs"], "first_selfcheck_turn": p["first_selfcheck"],
            "table_write_turns": p["table_write_msgs"], "num_turns": m["num_turns"],
            "delivered": m["delivered"], "result_subtype": m["result_subtype"],
            "tool_calls": m["tool_calls"], "prompt_sha256": m["prompt_sha256"]}

bare = sorted([(p, m) for p, m in J if p["tag"] == "ho_bare_t60" and (p.get("selfcheck_msgs") or 0) >= 1],
              key=lambda pm: (pm[0]["first_selfcheck"] or 0, pm[0]["run"]))[:5]
v2 = [(p, m) for p, m in J if p["tag"] == "ho_skill_v2_t60" and (p.get("selfcheck_msgs") or 0) >= 1]
out = {"consistency": chk, "audit_sheet_10": [row(p, m) for p, m in bare + v2],
       "n_audit_rows": len(bare) + len(v2),
       "note": "no run transcripts in the delivery pack -> content-level manual check NOT performed; "
               "this sheet lists the metadata a human would compare against transcripts"}
S.dump(out, "g4b_run_consistency.json")
print(json.dumps(out["consistency"], ensure_ascii=False, indent=1))
print("audit rows:", out["n_audit_rows"])
