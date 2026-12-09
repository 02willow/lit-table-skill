"""Check supplementary outputs against run metadata and frozen main statistics."""
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis_extra/results"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


checks = []


def check(name, condition):
    checks.append({"name": name, "passed": bool(condition)})
    print(("PASS " if condition else "FAIL ") + name)


stats = read(ROOT / "analysis/stats.json")
g1 = read(OUT / "g1_abstention.json")
g2 = read(OUT / "g2_j2_length.json")
g3 = read(OUT / "g3_prompt_overhead.json")
g4 = read(OUT / "g4_selfcheck.json")
check("420-run abstention identity", g1["identity_check"]["n_runs"] == 420
      and g1["identity_check"]["max_abs_dev"] < 1e-12)
model = next(x for x in g2["model_family"] if x["model"].startswith("M2 "))
check("length model is full rank", model["n_runs"] == 171
      and model["design_rank"] == model["design_columns"] == 32)
check("length-adjusted coefficient", abs(model["cond_coef"] + 0.3309319050264373) < 1e-8)
check("inject comparable payload", abs(g3["reconciled_overhead"]["INJ@60"]["total"] - 1373.2666666666667) < 1e-6)
check("v2 comparable payload", abs(g3["reconciled_overhead"]["S2@60"]["total"] - 1432.2111111111112) < 1e-6)
check("eight inject file readers", g3["INJ@60"]["n_runs_opening_skill_files"] == 8)
check("geometric cost ratio", abs(stats["C3"]["exploratory_INJ_vs_S2"]["cost"]["geo_mean_ratio"] - 0.8630746343339837) < 1e-12)
check("positive exploratory strict-support contrast", stats["C3"]["exploratory_INJ_vs_S2"]["sSCR"]["ci95"][0] > 0)
probe = g4["headline_B_vs_S2"]["V1_selfcheck_ge1"]
check("probe counts", probe["B"] == "62/90" and probe["S2"] == "5/90")
check("task-cluster rather than independent-run inference", probe["n_tasks"] == 30
      and "fisher_p" not in probe and "task_cluster_ci95_B_minus_S2" in probe)

for key, expected in [("num_turns", 0.6704161548359976), ("cost_cny", 0.5826792834566928)]:
    means = []
    for tag in ["ho_bare_t60", "ho_skill_v2_t60"]:
        values = defaultdict(list)
        for path in (ROOT / "runs/heldout" / tag).rglob("run.json"):
            row = read(path)
            values[row["task_id"]].append(row[key])
        means.append({task: statistics.mean(xs) for task, xs in values.items()})
    bare, skill = means
    ratio = math.exp(statistics.mean(math.log(skill[t] / bare[t]) for t in sorted(bare)))
    check(key + " ratio from raw metadata", abs(ratio - expected) < 1e-12)

for tag, delivery, validity in [("ho_bare_t30", 21, 17), ("ho_skill_v2_t30", 30, 29)]:
    rows = [json.loads(line) for line in (ROOT / "runs/heldout" / tag / "scores.jsonl").read_text().splitlines()]
    check(tag + " delivery and structural validity", sum(x["delivered"] for x in rows) == delivery
          and sum(x["valid"] for x in rows) == validity)
check("original preregistration documents included", all((ROOT / "docs/preregistration" / n).exists()
      for n in ["CLAIMS.md", "VALIDATION_PLAN.md"]))
check("background skill list included", (ROOT / "analysis/BACKGROUND_SKILLS.md").exists())
failed = sum(not x["passed"] for x in checks)
(OUT / "verification.json").write_text(json.dumps({"checks": checks, "failures": failed}, indent=2), encoding="utf-8")
raise SystemExit(1 if failed else 0)
