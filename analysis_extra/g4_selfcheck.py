"""G4 — re-count the 'bare agent writes its own quote checker' mechanism evidence under stricter criteria.

Source: analysis/data/trace_probe.jsonl (420 runs). trace_probe.py counts a *tool call* (Bash/Write/Edit) whose
JSON input matches

    CHK = (?i)(verbatim|quote).{0,200}(\\bin\\b\\s+\\w*text|find\\(|rapidfuzz|difflib|SequenceMatcher|normaliz)
          |(def\\s+\\w*(verify|check)\\w*)

excluding calls that mention verify_table.py. So the paper's 62/90 and 5/90 are counts of *runs with at least one
regex hit* — not of runs that demonstrably wrote and ran a checker file.

Stricter operationalisations tested here (all computable from the probe fields):
  V1  selfcheck_msgs >= 1                                   (what analyze.py used; = the paper's numbers)
  V2  selfcheck_msgs >= 2                                   (the pattern shows up in two separate tool calls)
  V3  selfcheck_msgs >= 1 and (write + edit >= 1)            (a Write/Edit tool call is also on record)
  V4  selfcheck_msgs >= 1 and table writing happened         (table_write_msgs non-empty)
  V5  checker call happens no later than the first table write (first_selfcheck <= min(table_write_msgs))

Run: python3 analysis_extra/g4_selfcheck.py
"""
import json, collections
import numpy as np
import a9stats as S

probe = [json.loads(l) for l in open(S.AD / "trace_probe.jsonl", encoding="utf-8")]
CONDS = {"ho_bare_t60": "B@60", "ho_skill_v2_t60": "S2@60", "ho_skill_v1_t60": "S1@60", "ho_inject_t60": "INJ@60"}

V = {
    "V1_selfcheck_ge1": lambda r: r["selfcheck_msgs"] >= 1,
    "V2_selfcheck_ge2": lambda r: r["selfcheck_msgs"] >= 2,
    "V3_selfcheck_and_write_or_edit": lambda r: r["selfcheck_msgs"] >= 1 and (r["write"] + r["edit"]) >= 1,
    "V4_selfcheck_and_table_written": lambda r: r["selfcheck_msgs"] >= 1 and bool(r["table_write_msgs"]),
    "V5_selfcheck_before_table": lambda r: r["selfcheck_msgs"] >= 1 and bool(r["table_write_msgs"])
    and r["first_selfcheck"] is not None and r["first_selfcheck"] <= min(r["table_write_msgs"]),
}

# NOTE: trace_probe 覆盖 8 个 tag（420 行）。run 字符串在不同 tag 间会重复（bare/H01_r1 在 t60 与 t30 各一条），
# 所以凡是按 run 集合做交集/计数的段落，一律限定在下面这 4 个 60-turn 条件内，并用 (tag, run) 复合键。
probe60 = [r for r in probe if r["tag"] in CONDS]
res = {"source": "analysis/data/trace_probe.jsonl", "n_runs": len(probe),
       "n_runs_4_conditions": len(probe60), "criteria": {}, "per_condition": {}}
for name, f in V.items():
    row = {}
    for tag, cond in CONDS.items():
        rs = [r for r in probe if r["tag"] == tag]
        k = sum(1 for r in rs if f(r))
        task_rates = collections.defaultdict(list)
        for run in rs:
            task_rates[run["run"].split("/")[1].split("_")[0]].append(float(f(run)))
        task_means = [float(np.mean(v)) for _, v in sorted(task_rates.items())]
        row[cond] = {"k": k, "n": len(rs), "rate": k / len(rs) if rs else None,
                     "task_cluster_ci95": S.boot_ci(task_means, idx=S.BOOT_IDX)[0],
                     "tasks_with_any": len(set(r["run"].split("/")[1].split("_")[0] for r in rs if f(r)))}
    res["criteria"][name] = row

# ---- agreement between the paper's criterion and the stricter ones ----
res["agreement"] = {}
for name in V:
    if name == "V1_selfcheck_ge1":
        continue
    key = lambda r: (r["tag"], r["run"])
    a = set(map(key, filter(V["V1_selfcheck_ge1"], probe60)))
    b = set(map(key, filter(V[name], probe60)))
    res["agreement"][name] = {"n_V1": len(a), "n_this": len(b), "n_both": len(a & b),
                              "dropped_by_this": len(a - b), "only_this": len(b - a)}

# ---- distribution of selfcheck_msgs, and the per-run detail behind the headline counts ----
for tag, cond in CONDS.items():
    rs = [r for r in probe if r["tag"] == tag]
    sc = np.array([r["selfcheck_msgs"] for r in rs])
    res["per_condition"][cond] = {"n": len(rs), "mean_selfcheck_msgs": float(sc.mean()),
                                  "median": float(np.median(sc)), "max": int(sc.max()),
                                  "n_zero": int((sc == 0).sum()), "n_ge2": int((sc >= 2).sum()),
                                  "runs_ge1": sorted(r["run"] for r in rs if r["selfcheck_msgs"] >= 1),
                                  "runs_ge1_dropped_if_V3": sorted(r["run"] for r in rs
                                                                   if r["selfcheck_msgs"] >= 1 and (r["write"] + r["edit"]) == 0)}

# ---- task-paired descriptive contrasts; repeated runs are not independent trials ----
res["headline_B_vs_S2"] = {}
for name, f in V.items():
    b = [r for r in probe if r["tag"] == "ho_bare_t60"]
    s = [r for r in probe if r["tag"] == "ho_skill_v2_t60"]
    kb = sum(1 for r in b if f(r)); ks = sum(1 for r in s if f(r))
    def by_task(runs):
        out = collections.defaultdict(list)
        for run in runs:
            out[run["run"].split("/")[1].split("_")[0]].append(float(f(run)))
        return {key: float(np.mean(v)) for key, v in out.items()}
    bt, st = by_task(b), by_task(s)
    differences = [bt[t] - st[t] for t in sorted(set(bt) & set(st))]
    res["headline_B_vs_S2"][name] = {"B": f"{kb}/{len(b)}", "S2": f"{ks}/{len(s)}",
                                     "diff_pp": 100 * (kb / len(b) - ks / len(s)),
                                     "n_tasks": len(differences),
                                     "task_cluster_ci95_B_minus_S2": S.boot_ci(differences, idx=S.BOOT_IDX)[0],
                                     "inference_note": "Exploratory task-cluster interval; no run-independent Fisher test."}

# ---- can the claim be checked against code? (raw traces are not in the delivery package) ----
res["trace_availability"] = {
    "trace_jsonl_present": 0,
    "note": "run dirs in runs/heldout/<tag>/<cond>/<task>_r<rep>/ contain only run.json in this package; "
            "trace.jsonl (the source trace_probe.py read) is not shipped, so the matched code cannot be inspected "
            "here and a 10-run manual hit-accuracy check cannot be done from this package."}

path = S.dump(res, "g4_selfcheck.json")
print(json.dumps({k: res[k] for k in ["criteria", "agreement", "headline_B_vs_S2"]}, indent=1))
print(json.dumps(res["per_condition"], indent=1)[:1200])
print("->", path)
