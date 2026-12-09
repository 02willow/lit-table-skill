"""Shared statistics helpers for the A9 revision-number checks.

Definitions are copied verbatim in behaviour from analysis/scripts/analyze.py:
  * unit = task (30 held-out tasks), reps averaged first
  * task-cluster bootstrap, 10,000 resamples, seed 20261126, percentile 2.5/97.5
  * Wilcoxon signed-rank with scipy defaults (zero_method='wilcox', zeros dropped)
  * Holm family correction inside a family of tests
  * Wilson interval for proportions

Only reads committed files of the delivery package. No network, no API calls.
"""
import collections, csv, json, math, pathlib
import numpy as np
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
SEED, NB = 20261126, 10000
TAGS = {"B@60": "ho_bare_t60", "S2@60": "ho_skill_v2_t60", "S1@60": "ho_skill_v1_t60",
        "INJ@60": "ho_inject_t60", "B@30": "ho_bare_t30", "S2@30": "ho_skill_v2_t30",
        "B@15": "ho_bare_t15", "S2@15": "ho_skill_v2_t15"}
HO = ROOT / "runs/heldout"
AD = ROOT / "analysis/data"
TAB = ROOT / "analysis/tables"
BOOT_IDX = np.random.default_rng(SEED).integers(0, 30, size=(NB, 30))


def per_run_table():
    """per_run.csv -> list of dicts with numeric fields coerced."""
    num = {"rep": int, "delivered": int, "valid": int, "UCR": float, "MER": float, "abst": float,
           "turns": int, "cost": float, "in_tok": int, "out_tok": int, "sec": float,
           "skill_load_tok": int, "sSCR": float, "lSCR": float, "J2": float, "J3": float,
           "selfcheck": int}
    rows = []
    for r in csv.DictReader(open(TAB / "per_run.csv", encoding="utf-8")):
        for k, f in num.items():
            v = (r.get(k) or "").strip()
            r[k] = f(v) if v not in ("", "None", "nan") else None
        r["skill"] = (r["skill"] == "True")
        rows.append(r)
    return rows


def scores(tag):
    return {json.loads(l)["run_id"]: json.loads(l) for l in open(HO / tag / "scores.jsonl", encoding="utf-8")}


def run_json(tag):
    """{run_id: run.json} for one condition tag."""
    out = {}
    for p in sorted((HO / tag).rglob("run.json")):
        if ".failed_" in str(p):
            continue
        j = json.loads(p.read_text(encoding="utf-8"))
        out[j["run_id"]] = j
    return out


def task_means(rows, cond, key, only=None):
    d = collections.defaultdict(list)
    for r in rows:
        if r["cond"] != cond:
            continue
        v = r.get(key)
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        if only is not None and not only(r):
            continue
        d[r["task"]].append(float(v))
    return {t: float(np.mean(v)) for t, v in d.items()}


def boot_ci(vals, alpha=0.05, stat=np.mean, idx=None):
    v = np.asarray(vals, float)
    n = len(v)
    I = idx if (idx is not None and n == 30) else np.random.default_rng(SEED).integers(0, n, size=(NB, n))
    bs = np.array([stat(v[i]) for i in I])
    return [float(np.quantile(bs, alpha / 2)), float(np.quantile(bs, 1 - alpha / 2))], bs


def paired(rows, a_cond, b_cond, key, only=None, log=False, alt="two-sided", idx=None):
    A = task_means(rows, a_cond, key, only)
    B = task_means(rows, b_cond, key, only)
    ts = sorted(set(A) & set(B))
    d = np.array([math.log(A[t] / B[t]) if log else A[t] - B[t] for t in ts])
    ci, bs = boot_ci(d, idx=idx if idx is not None else BOOT_IDX)
    nz = int(np.sum(d != 0))
    p = float(stats.wilcoxon(d, alternative=alt).pvalue) if nz > 0 else 1.0
    sd = float(np.std(d, ddof=1)) if len(d) > 1 else float("nan")
    out = {"a": a_cond, "b": b_cond, "metric": key, "n_tasks": len(ts), "n_nonzero": nz,
           "mean_a": float(np.mean([A[t] for t in ts])), "mean_b": float(np.mean([B[t] for t in ts])),
           "mean_diff": float(d.mean()), "ci95": ci, "median_diff": float(np.median(d)),
           "d_z": float(d.mean() / sd) if sd and sd > 0 else None, "wilcoxon_p": p,
           "alternative": alt, "log_ratio": log,
           "one_sided_95": [float(np.quantile(bs, 0.05)), float(np.quantile(bs, 0.95))],
           "per_task": {t: float(x) for t, x in zip(ts, d)}}
    if log:
        out.update(geo_mean_ratio=float(math.exp(d.mean())),
                   ratio_ci95=[math.exp(ci[0]), math.exp(ci[1])])
    return out


def paired_raw(a_map, b_map, idx=None):
    """Same test, but from two precomputed {task: value} maps (e.g. task-level regression coefficients)."""
    ts = sorted(set(a_map) & set(b_map))
    d = np.array([a_map[t] - b_map[t] for t in ts], float)
    ci, bs = boot_ci(d, idx=idx if idx is not None else BOOT_IDX)
    nz = int(np.sum(d != 0))
    p = float(stats.wilcoxon(d).pvalue) if nz > 0 else 1.0
    sd = float(np.std(d, ddof=1)) if len(d) > 1 else float("nan")
    return {"n_tasks": len(ts), "n_nonzero": nz, "mean_diff": float(d.mean()), "ci95": ci,
            "median_diff": float(np.median(d)), "d_z": float(d.mean() / sd) if sd > 0 else None,
            "wilcoxon_p": p, "per_task": {t: float(x) for t, x in zip(ts, d)}}


def holm(ps):
    m = len(ps)
    order = np.argsort(ps)
    adj = [0.0] * m
    run = 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * ps[i]))
        adj[i] = run
    return adj


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [c - h, c + h]


def dump(obj, name):
    out = pathlib.Path(__file__).resolve().parent / "results"
    out.mkdir(exist_ok=True)
    (out / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    return str(out / name)