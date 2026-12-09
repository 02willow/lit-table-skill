"""Score one batch tag with eval/scorer and push per-run rows to the experiment board (exp_sdk).
python report_batch.py --tag g1_bare [--name "..."]  -> writes <runs>/<tag>/scores.jsonl + summary.json
Evaluation type: real_gt (tier-1 deterministic metrics, eval/RUBRIC.md section 2)."""
import argparse, json, sys, statistics as st, pathlib
import common as C
sys.path.insert(0, str(C.REPO / "eval/scorer")); import score as S
ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--name"); ap.add_argument("--no-board", action="store_true")
a = ap.parse_args(); d = C.RUNS / a.tag
import os
sys.argv = ["score.py", "--runs", str(d), "--out", str(d / "scores.jsonl"), "--car-model", os.environ.get("A9_MINILM", str(C.TOOLS / "models/minilm"))]
scores = S.main()
runs = {json.loads(p.read_text())["run_id"]: json.loads(p.read_text()) for p in d.rglob("run.json") if ".failed_" not in str(p)}
r3 = lambda x: None if x is None else round(x, 3)
rows = []
for s in scores:
    if s["run_id"] not in runs: continue
    r = runs[s["run_id"]]
    rows.append({"run": s["run_id"], "cond": s["condition"], "task": s["task_id"], "valid": s["valid"], "delivered": s["delivered"], "cap_no_table": int(bool(r.get("turn_cap_no_table"))),
                 "UCR": round(s["UCR"], 3), "UCR_v1": round(s["UCR_v1"], 3), "abst": round(s["abstention_rate"], 3), "CAR": r3(s.get("CAR")),
                 "MER": round(s["MER"], 3), "NFR": None if s["NFR"] is None else round(s["NFR"], 3), "quotes_ok": "%d/%d" % (s["quotes_ok"], s["quotes"]),
                 "parse": s["parse"], "status": r["exit_status"], "turns": r["num_turns"], "in_hit": r["input_tokens_cache_hit"],
                 "in_miss": r["input_tokens_cache_miss"], "out": r["output_tokens"], "cny": r["cost_cny"], "sec": r["wall_clock_s"],
                 "skill": r["skill_triggered"], "max_turns": r.get("max_turns"),
                 "skill_load_tok": r.get("skill_load_tokens"), "skill_script_tok": r.get("skill_script_output_tokens")})
summ = {}
for c in sorted({x["cond"] for x in rows}):
    xs = [x for x in rows if x["cond"] == c]
    dl = [x for x in xs if x["delivered"]]; cars = [x["CAR"] for x in xs if x["CAR"] is not None]
    mean = lambda v: st.mean(v) if v else None
    summ[c] = {"n": len(xs), "UCR_mean": st.mean(x["UCR"] for x in xs), "MER_mean": st.mean(x["MER"] for x in xs),
               "delivery_rate": st.mean(x["delivered"] for x in xs), "cap_no_table_rate": st.mean(x["cap_no_table"] for x in xs),
               "n_delivered": len(dl), "UCR_delivered_mean": mean([x["UCR"] for x in dl]), "MER_delivered_mean": mean([x["MER"] for x in dl]),
               "UCR_v1_mean": st.mean(x["UCR_v1"] for x in xs), "abstention_rate_mean": st.mean(x["abst"] for x in xs),
               "CAR_mean_open": mean(cars), "n_CAR": len(cars),
               "skill_load_tokens_mean": mean([x["skill_load_tok"] for x in xs if x["skill_load_tok"] is not None]),
               "skill_script_tokens_mean": mean([x["skill_script_tok"] for x in xs if x["skill_script_tok"] is not None]),
               "valid_rate": st.mean(x["valid"] for x in xs), "cny_mean": st.mean(x["cny"] for x in xs),
               "cny_total": sum(x["cny"] for x in xs), "turns_mean": st.mean((x["turns"] or 0) for x in xs),
               "sec_mean": st.mean(x["sec"] for x in xs), "skill_trigger_rate": st.mean(bool(x["skill"]) for x in xs),
               "out_tokens_mean": st.mean(x["out"] for x in xs), "in_tokens_mean": st.mean(x["in_hit"] + x["in_miss"] for x in xs)}
(d / "summary.json").write_text(json.dumps({"rows": rows, "summary": summ}, indent=1, ensure_ascii=False))
print(json.dumps(summ, indent=1))
print("rubric v1.1: UCR excludes abstentions from the denominator; no-table runs count UCR=1 and MER=1 in *_mean; *_delivered_* only over runs that saved table.json")
if not a.no_board:
    from exp_sdk import Experiment
    exp = Experiment(name=a.name or "a9-lit-table " + a.tag, description="lit-table %s: tier-1 deterministic scores (real_gt) + cost per run" % a.tag)
    for k, x in enumerate(rows):
        exp.log_row("runs", x, key=x["run"])
        exp.log({"UCR": x["UCR"], "MER": x["MER"], "cost_cny": x["cny"]}, step=k)
    for c, v in summ.items():
        for m in ("UCR_mean", "UCR_delivered_mean", "delivery_rate", "abstention_rate_mean", "MER_mean", "valid_rate", "CAR_mean_open", "cny_mean", "skill_trigger_rate", "skill_load_tokens_mean"):
            if v.get(m) is not None: exp.log_scalar("%s/%s" % (c, m), round(v[m], 4))
    exp.finish("done", message=json.dumps({c: {"UCR": round(v["UCR_mean"], 3), "MER": round(v["MER_mean"], 3)} for c, v in summ.items()}))
    (d / "exp_id.txt").write_text(str(getattr(exp, "exp_id", "")))
