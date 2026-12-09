"""Targeted check: key headline numbers in FINDINGS/NARRATIVE vs the exact stats.json path (the generic
verify_numbers.py is permissive because the value pool is large). Exit 1 on any mismatch."""
import json, pathlib, sys
R = pathlib.Path(__file__).resolve().parents[2]; S = json.load(open(R / "analysis/stats.json"))
def g(path):
    x = S
    for k in path.split("/"): x = x[int(k)] if isinstance(x, list) else x[k]
    return x
CHECK = [("C1/dUCR/mean_diff", -0.104, 3), ("C1/dUCR/ci95/0", -0.176, 3), ("C1/dUCR/ci95/1", -0.045, 3), ("C1/dUCR/wilcoxon_p", 2.1e-4, 5),
 ("C1/dSCR_lenient/mean_diff", 0.152, 3), ("C1/dJ2_delivered/mean_diff", -0.45, 2), ("C1/dJ2_delivered/ci95/0", -0.66, 2), ("C1/dJ2_delivered/ci95/1", -0.18, 2),
 ("C1/relative_reduction", 0.89, 2), ("C1/dMER/mean_diff", -0.075, 3), ("C1/dJ2_fill1/mean_diff", -0.22, 2), ("C1/dJ2_fill1/wilcoxon_p", 0.084, 3),
 ("C6/all_runs/mean_diff", 0.200, 3), ("C6/all_runs/ci95/0", 0.139, 3), ("C6/all_runs/ci95/1", 0.268, 3), ("C6/all_runs/d_z", 1.10, 2),
 ("C6/delivered_only_exploratory/mean_diff", 0.166, 3), ("exploratory_C6_value_length/skill_v2/yes_rate_standardised_to_bare_length_mix", 0.718, 3),
 ("exploratory_C6_value_length/bare/yes_rate_crude", 0.628, 3), ("exploratory_C6_value_length/inject/yes_rate_standardised_to_bare_length_mix", 0.740, 3),
 ("E1/efficiency/turns/geo_mean_ratio", 0.670, 3), ("E1/efficiency/cost/geo_mean_ratio", 0.583, 3), ("E1/efficiency/in_tok/geo_mean_ratio", 0.414, 3),
 ("E1/efficiency/turns/ratio_ci95/1", 0.776, 3), ("E1/efficiency/cost/ratio_ci95/1", 0.661, 3), ("E1/efficiency/in_tok/ratio_ci95/1", 0.521, 3),
 ("E1/noninf_delivery/one_sided_95/0", 0.022, 3), ("E1/noninf_UCR_delivered/one_sided_95/1", -0.021, 3), ("E1/exploratory_wallclock/geo_mean_ratio", 0.657, 3),
 ("E2/30/mcnemar/p_exact_two_sided", 0.0039, 4), ("E2/30/mcnemar/diff", 0.30, 2), ("E2/15/mcnemar/p_exact_two_sided", 1.4e-4, 5),
 ("E2/A10_pseudo_curve_from_60/B@60/tte_le_15", 0.367, 3), ("E2/A10_pseudo_curve_from_60/S2@60/tte_le_15", 0.811, 3), ("E2/A10_pseudo_curve_from_60/S2@60/tte_le_30", 0.978, 3),
 ("C2/dUCR_v2_minus_v1/mean_diff", -0.022, 3), ("C2/dUCR_v2_minus_v1/wilcoxon_p", 0.23, 2), ("C2/dStrictSCR_v2_minus_v1_exploratory/mean_diff", 0.115, 3),
 ("C2/dCost_log_v2_v1_exploratory/geo_mean_ratio", 1.16, 2), ("C2/dTurns_log_v2_v1_exploratory/geo_mean_ratio", 1.13, 2),
 ("C3/3c_dUCR_INJ_minus_S2/mean_diff", -0.007, 3), ("C3/3c_TOST_paired_t/p_tost", 8.1e-4, 5), ("C3/exploratory_INJ_vs_S2/cost/geo_mean_ratio", 0.863, 3),
 ("C3/exploratory_INJ_vs_S2/sSCR/mean_diff", 0.064, 3), ("exploratory_A1/spearman_rho", 0.21, 2), ("exploratory_A1/spearman_p", 0.26, 2),
 ("cost_anomaly_B15_vs_B30/paired_total_diff_wilcoxon_p", 0.58, 2), ("cost_anomaly_B15_vs_B30/B15_without_H12_mean", 0.0886, 4),
 ("cost_anomaly_B15_vs_B30/paired_first15_diff_mean", 0.018, 3), ("cost_anomaly_B15_vs_B30/miss_share_of_input/ho_bare_t15", 0.088, 3),
 ("exploratory_strata/aspect_mode/specified/geo_cost_ratio", 0.63, 2), ("exploratory_strata/aspect_mode/open/geo_cost_ratio", 0.54, 2),
 ("exploratory_strata/aspect_mode/open/dUCR", -0.165, 3), ("exploratory_strata/aspect_mode/specified/dUCR", -0.044, 3),
 ("conditions/B@60/UCR/mean", 0.117, 3), ("conditions/S2@60/UCR/mean", 0.013, 3), ("conditions/B@60/sSCR/mean", 0.564, 3), ("conditions/S2@60/sSCR/mean", 0.764, 3),
 ("conditions/INJ@60/sSCR/mean", 0.829, 3), ("conditions/S1@60/sSCR/mean", 0.649, 3), ("conditions/B@60/J3_delivered/mean", 4.57, 2), ("conditions/S2@60/J3_delivered/mean", 4.02, 2)]
bad = 0
for p, want, d in CHECK:
    v = g(p); ok = round(v, d) == round(want, d) or (abs(want) < 0.01 and abs(v - want) / abs(want) < 0.06)
    print("OK " if ok else "BAD", p, round(v, 6), want); bad += not ok
print("mismatches:", bad); sys.exit(1 if bad else 0)
