"""Figures for A9 round-1 analysis (Felix). Reads analysis/stats.json and analysis/tables/per_task.csv only.
python analysis/scripts/make_figures.py   (from a9_skill/)  -> analysis/figures/*.png"""
import json, csv, pathlib
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[2]; A = ROOT / "analysis"; F = A / "figures"; F.mkdir(exist_ok=True)
S = json.load(open(A / "stats.json")); C = S["conditions"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
COL = {"B": "#7f7f7f", "S2": "#1f77b4", "S1": "#9ecae1", "INJ": "#ff7f0e"}

# ---- Fig 1: budget curve (E2) ----
T = [15, 30, 60]
fig, ax = plt.subplots(1, 3, figsize=(10, 3.1))
for c, lab in (("B", "bare"), ("S2", "skill v2")):
    d = [S["E2"][str(t)][f"{c}@{t}"]["delivery"] for t in T]
    lo = [S["E2"][str(t)][f"{c}@{t}"]["wilson95"][0] for t in T]; hi = [S["E2"][str(t)][f"{c}@{t}"]["wilson95"][1] for t in T]
    ax[0].errorbar(T, d, yerr=[np.subtract(d, lo), np.subtract(hi, d)], marker="o", capsize=3, color=COL[c], label=lab)
    u = [C[f"{c}@{t}"]["UCR"]["mean"] for t in T]; ul = [C[f"{c}@{t}"]["UCR"]["ci95"][0] for t in T]; uh = [C[f"{c}@{t}"]["UCR"]["ci95"][1] for t in T]
    ax[1].errorbar(T, u, yerr=[np.subtract(u, ul), np.subtract(uh, u)], marker="o", capsize=3, color=COL[c], label=lab)
    k = [C[f"{c}@{t}"]["cost"]["mean"] for t in T]; kl = [C[f"{c}@{t}"]["cost"]["ci95"][0] for t in T]; kh = [C[f"{c}@{t}"]["cost"]["ci95"][1] for t in T]
    ax[2].errorbar(T, k, yerr=[np.subtract(k, kl), np.subtract(kh, k)], marker="o", capsize=3, color=COL[c], label=lab)
ax[0].axhline(0.9, ls=":", c="k", lw=0.8)
ax[0].set(title="Delivery rate (saved table.json)", xlabel="max_turns", ylim=(0, 1.05), xticks=T)
ax[1].set(title="UCR, all runs (no table = 1)", xlabel="max_turns", ylim=(0, 1), xticks=T)
ax[2].set(title="Cost per run (CNY)", xlabel="max_turns", xticks=T, ylim=(0, None))
ax[0].legend(frameon=False)
fig.text(0.01, 0.01, "@60: 3 reps x 30 tasks; @15/@30: 1 rep x 30 tasks. Error bars: Wilson 95% (delivery, per run); task-cluster bootstrap 95% (UCR, cost). "
         "exp_id in stats.json meta.", fontsize=6.5)
fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(F / "fig1_budget_curve.png", dpi=200); plt.close(fig)

# ---- Fig 2: efficiency at @60 (E1 + C3 exploratory) ----
conds = ["B@60", "S1@60", "S2@60", "INJ@60"]; labs = ["bare", "skill v1", "skill v2", "v2 inject"]; cols = [COL["B"], COL["S1"], COL["S2"], COL["INJ"]]
mets = [("turns", "Turns (num_turns)", 1), ("in_tok", "Input tokens (M)", 1e6), ("cost", "Cost per run (CNY)", 1), ("sec", "Wall clock (s)", 1)]
fig, ax = plt.subplots(1, 4, figsize=(11, 2.9))
for a, (m, t, sc) in zip(ax, mets):
    v = [C[c][m]["mean"] / sc for c in conds]; lo = [C[c][m]["ci95"][0] / sc for c in conds]; hi = [C[c][m]["ci95"][1] / sc for c in conds]
    a.bar(range(4), v, color=cols, yerr=[np.subtract(v, lo), np.subtract(hi, v)], capsize=3)
    a.set_xticks(range(4)); a.set_xticklabels(labs, rotation=25); a.set_title(t)
e = S["E1"]["efficiency"]
fig.suptitle("Same budget (max_turns 60). Geo-mean ratio skill v2 / bare: turns %.2f, cost %.2f, input tokens %.2f (Holm p < 1e-4 each)"
             % (e["turns"]["geo_mean_ratio"], e["cost"]["geo_mean_ratio"], e["in_tok"]["geo_mean_ratio"]), fontsize=8.5)
fig.text(0.01, 0.01, "Bars: mean over 30 task means; error bars: task-cluster bootstrap 95% CI.", fontsize=6.5)
fig.tight_layout(rect=(0, 0.05, 1, 0.93)); fig.savefig(F / "fig2_efficiency.png", dpi=200); plt.close(fig)

# ---- Fig 3: failure types (primary label share) ----
order = ["B@15", "S2@15", "B@30", "S2@30", "B@60", "S1@60", "S2@60", "INJ@60"]
cats = [("F6_no_table", "no table: turn cap (F6)", "#d62728"), ("Fx_clarify_stop", "no table: stopped to ask (H29)", "#e377c2"),
        ("F1", "F1 invalid (e.g. >6 columns)", "#ff7f0e"), ("F3", "F3 metadata error", "#bcbd22"), ("F5", "F5 >=1 cell judged 'no'", "#9467bd"),
        ("F4", "F4 >=1 non-verbatim quote", "#c5b0d5"), ("F6_cap_after_table", "cap hit after table saved", "#ff9896"), ("none", "no failure label", "#c7e9c0")]
fig, ax = plt.subplots(figsize=(9, 3.3)); bottom = np.zeros(len(order))
for k, lab, col in cats:
    v = np.array([S["failures"]["primary"][c].get(k, 0) / C[c]["n_runs"] for c in order])
    ax.bar(range(len(order)), v, bottom=bottom, color=col, label=lab); bottom += v
ax.set_xticks(range(len(order))); ax.set_xticklabels(order); ax.set_ylabel("share of runs"); ax.set_ylim(0, 1)
ax.legend(fontsize=6.5, bbox_to_anchor=(1.01, 1), loc="upper left", frameon=False)
ax.set_title("Primary failure label per run (precedence: no-table cause > F1 > F2 > F3 > F5 > F4 > cap-after-table)", fontsize=8)
fig.text(0.01, 0.01, "F5 needs LLM J1 over all cells: only available @60. F0 (not triggered) = 0 in all skill runs. F2 = 1 run (B@60, INJ@60 each).", fontsize=6.5)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(F / "fig3_failure_types.png", dpi=200); plt.close(fig)

# ---- Fig 4: per-task cost ratio S2/B @60 and quality deltas (when not to use) ----
rows = list(csv.DictReader(open(A / "tables/per_task.csv")))
r = sorted(rows, key=lambda x: float(x["cost|S2@60"]) / float(x["cost|B@60"]))
fig, ax = plt.subplots(1, 2, figsize=(10, 3.4))
ratio = [float(x["cost|S2@60"]) / float(x["cost|B@60"]) for x in r]
ax[0].bar(range(30), ratio, color=[COL["S2"] if v < 1 else "#d62728" for v in ratio]); ax[0].axhline(1, c="k", lw=0.8)
ax[0].set_xticks(range(30)); ax[0].set_xticklabels([x["task"] for x in r], rotation=90, fontsize=6); ax[0].set_title("Cost ratio skill v2 / bare per task (@60, 3 reps each)")
du = [float(x["UCR|S2@60"]) - float(x["UCR|B@60"]) for x in rows]; ds = [float(x["sSCR|S2@60"]) - float(x["sSCR|B@60"]) for x in rows]
ax[1].scatter(du, ds, s=14, color=COL["S2"])
for x, a, b in zip(rows, du, ds):
    if a < -0.15 or b < 0: ax[1].annotate(x["task"], (a, b), fontsize=6)
ax[1].axhline(0, c="k", lw=0.6); ax[1].axvline(0, c="k", lw=0.6)
ax[1].set(xlabel="ΔUCR all runs (v2 − bare), lower = better", ylabel="Δ strict SCR (v2 − bare)", title="Per-task quality deltas (@60)")
fig.tight_layout(); fig.savefig(F / "fig4_per_task.png", dpi=200); plt.close(fig)
print("figures:", sorted(p.name for p in F.glob("*.png")))
