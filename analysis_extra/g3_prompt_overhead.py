"""G3 — what the token column in Table 1 actually measures, and where the injected body is billed.

Facts established here, each traceable to a file:
  * Table 1's inject entry (174.27) is the mean `skill_load_tokens` of the 60 inject runs, i.e. tokenised skill
    *files those runs opened themselves* (run.json: skill_load_tokens / skill_files_loaded). Inject runs have
    skill_description_tokens = null because no skill is registered for them.
  * The injected body is logged separately per run as `inject_prompt_tokens` (run.json), measured as the
    tokenised difference between the inject prompt and the bare prompt (harness/run_condition.py:prompt_for +
    common.ds_tokens). Mean over the 60 runs is reported below.
  * That body sits in the user prompt passed with `-p`, so it is part of the prompt the API bills; the proxy
    reads prompt tokens from the API usage. Consistency evidence: first_request.system_chars is identical in
    every condition (7172), so the body is not in the system prompt.

Run: python3 analysis_extra/g3_prompt_overhead.py
"""
import json
import numpy as np
import a9stats as S

rows = S.per_run_table()
res = {}

def stats_of(v, label):
    v = np.asarray([x for x in v if x is not None], float)
    if not len(v):
        return {"label": label, "n": 0}
    return {"label": label, "n": int(len(v)), "mean": float(v.mean()), "median": float(np.median(v)),
            "min": float(v.min()), "max": float(v.max()), "sd": float(v.std(ddof=1)) if len(v) > 1 else None,
            "ci95_t": [float(v.mean() - 1.96 * v.std(ddof=1) / np.sqrt(len(v))),
                       float(v.mean() + 1.96 * v.std(ddof=1) / np.sqrt(len(v)))] if len(v) > 2 else None}

for tag, cond in [("ho_inject_t60", "INJ@60"), ("ho_skill_v2_t60", "S2@60"), ("ho_skill_v1_t60", "S1@60"),
                  ("ho_bare_t60", "B@60")]:
    J = list(S.run_json(tag).values())
    res[cond] = {
        "n_runs": len(J),
        "inject_prompt_tokens": stats_of([j.get("inject_prompt_tokens") for j in J], "inject_prompt_tokens"),
        "skill_load_tokens": stats_of([j.get("skill_load_tokens") for j in J], "skill_load_tokens"),
        "skill_load_chars": stats_of([j.get("skill_load_chars") for j in J], "skill_load_chars"),
        "skill_description_tokens": stats_of([j.get("skill_description_tokens") for j in J], "skill_description_tokens"),
        "skill_script_output_tokens": stats_of([j.get("skill_script_output_tokens") for j in J], "skill_script_output_tokens"),
        "api_requests": stats_of([j.get("main_requests") for j in J], "main_requests"),
        "system_chars_first_request": sorted(set(j["first_request"]["system_chars"] for j in J)),
        "tools_chars_first_request": sorted(set(j["first_request"]["tools_chars"] for j in J)),
        "n_runs_opening_skill_files": int(sum(1 for j in J if (j.get("skill_load_tokens") or 0) > 0)),
        "n_runs_with_description_tokens": int(sum(1 for j in J if j.get("skill_description_tokens") is not None)),
    }

# ---- cross-check the 174.27 in Table 1 against per_run.csv and against run.json ----
inj_rows = [r for r in rows if r["cond"] == "INJ@60"]
res["table1_crosscheck"] = {
    "per_run_csv_mean_skill_load_tok": float(np.mean([r["skill_load_tok"] for r in inj_rows])),
    "run_json_mean_skill_load_tokens": res["INJ@60"]["skill_load_tokens"]["mean"],
    "stats_json_conditions_INJ_skill_load_tok": json.load(open(S.ROOT / "analysis/stats.json", encoding="utf-8"))
    ["conditions"]["INJ@60"]["skill_load_tok"],
    "S2_prompt_overhead_as_printed_in_method": 1376.21,
    "S2_measured_skill_load_tokens_mean": res["S2@60"]["skill_load_tokens"]["mean"],
}

# ---- how much of in_tok the injected body accounts for (tokens x requests) ----
per = []
for j in S.run_json("ho_inject_t60").values():
    it = j["input_tokens_cache_hit"] + j["input_tokens_cache_miss"]
    per.append({"run": j["run_id"], "in_tok": it, "body_tokens": j["inject_prompt_tokens"],
                "requests": j["main_requests"],
                "body_x_requests": j["inject_prompt_tokens"] * j["main_requests"],
                "share_of_in_tok": j["inject_prompt_tokens"] * j["main_requests"] / it if it else None,
                "cost_cny": j["cost_cny"]})
sh = np.array([p["share_of_in_tok"] for p in per if p["share_of_in_tok"] is not None])
res["body_share_of_input_tokens_INJ"] = {"n": int(len(sh)), "mean_share": float(sh.mean()),
                                         "median_share": float(np.median(sh)),
                                         "min": float(sh.min()), "max": float(sh.max()),
                                         "note": "body tokens x main_requests / (cache_hit+cache_miss input tokens); "
                                                 "an upper-bound style estimate, not a metered split"}
res["per_run_INJ"] = per

# ---- reconciled per-run skill payload ----
res["reconciled_overhead"] = {
    "INJ@60": {"prompt_body_tokens": res["INJ@60"]["inject_prompt_tokens"]["mean"],
               "files_opened_tokens": res["INJ@60"]["skill_load_tokens"]["mean"],
               "total": res["INJ@60"]["inject_prompt_tokens"]["mean"] + res["INJ@60"]["skill_load_tokens"]["mean"]},
    "S2@60": {"prompt_body_tokens": 0.0,
              "files_opened_tokens": res["S2@60"]["skill_load_tokens"]["mean"],
              "description_tokens": res["S2@60"]["skill_description_tokens"]["mean"],
              "total": res["S2@60"]["skill_load_tokens"]["mean"] + res["S2@60"]["skill_description_tokens"]["mean"]},
}
res["reconciled_overhead"]["note"] = ("INJ carries the body once in the prompt; S2 loads it via the Skill tool. "
                                      "Both land in the same context, so the like-for-like overhead is "
                                      "~1.2k + files for inject vs ~1.28k + 56 for S2.")

# ---- cost gap behind the 'inject is ~14% cheaper' line ----
for c in ["B@60", "S2@60", "INJ@60", "S1@60"]:
    v = [r["cost"] for r in rows if r["cond"] == c and r["cost"] is not None]
    res.setdefault("cost_per_run", {})[c] = {"n": len(v), "mean": float(np.mean(v)), "median": float(np.median(v))}
mc = res["cost_per_run"]
res["cost_ratio"] = {"S2_over_B": mc["S2@60"]["mean"] / mc["B@60"]["mean"],
                     "INJ_over_S2": mc["INJ@60"]["mean"] / mc["S2@60"]["mean"],
                     "INJ_over_B": mc["INJ@60"]["mean"] / mc["B@60"]["mean"],
                     "task_level_paired_INJ_vs_S2": {k: v for k, v in S.paired(rows, "INJ@60", "S2@60", "cost", log=True).items() if k != "per_task"}}

path = S.dump(res, "g3_prompt_overhead.json")
print(json.dumps({k: res[k] for k in ["table1_crosscheck", "body_share_of_input_tokens_INJ", "reconciled_overhead",
                                      "cost_per_run", "cost_ratio"]}, indent=1))
for c in res:
    if c in ("B@60", "S2@60", "S1@60", "INJ@60"):
        r = res[c]
        print(c, "inject_body", r["inject_prompt_tokens"].get("mean"), "skill_load", r["skill_load_tokens"].get("mean"),
              "desc", r["skill_description_tokens"].get("mean"), "runs_open", r["n_runs_opening_skill_files"],
              "sys_chars", r["system_chars_first_request"], "req", r["api_requests"].get("mean"))
print("->", path)