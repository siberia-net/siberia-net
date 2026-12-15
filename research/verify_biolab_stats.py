"""Verify BioLab statistics against SciPy in the research environment.

This script is a development check only. SciPy is not imported by the product
runtime and remains optional for verification. Results are written to
``research/biolab_stats_verification.json``.

Run:
    python research/verify_biolab_stats.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.core import biolab  # noqa: E402

CASES = [
    {
        "name": "small_clear_difference",
        "a": [1.0, 1.2, 0.9],
        "b": [3.0, 3.3, 2.8],
    },
    {
        "name": "damage_like_groups",
        "a": [70.0, 72.0, 68.0, 71.0, 69.0],
        "b": [60.0, 65.0, 58.0, 62.0],
    },
    {
        "name": "ties_and_overlap",
        "a": [1.0, 2.0, 2.0, 3.0, 4.0],
        "b": [2.0, 2.0, 3.0, 5.0],
    },
    {
        "name": "negative_direction",
        "a": [12.0, 15.0, 11.0, 14.0],
        "b": [18.0, 21.0, 17.0, 20.0, 19.0],
    },
]
DFS = [1, 2, 5, 10, 10.5, 30.5]


def main() -> int:
    try:
        from scipy import stats
    except ImportError as error:  # pragma: no cover - research environment check
        raise SystemExit(f"SciPy is required for this research check: {error}")

    report: dict[str, object] = {
        "schema": "kardon.biolab-stats-verification/1",
        "stats_version": biolab.STATS_VERSION,
        "reference": "scipy.stats",
        "cases": [],
        "t_critical": [],
        "ok": True,
    }
    max_abs_error = {"welch_t": 0.0, "welch_p": 0.0, "welch_df": 0.0,
                     "mann_whitney_p": 0.0, "t_critical": 0.0}
    for case in CASES:
        a, b = case["a"], case["b"]
        ours = biolab.welch_test(a, b)
        ref = stats.ttest_ind(a, b, equal_var=False)
        our_mw = biolab.mann_whitney(a, b)
        ref_mw = stats.mannwhitneyu(
            a, b, alternative="two-sided", method="asymptotic", use_continuity=True
        )
        errors = {
            "welch_t": abs(float(ours["t"]) - float(ref.statistic)),
            "welch_p": abs(float(ours["p_value"]) - float(ref.pvalue)),
            "welch_df": abs(float(ours["df"]) - float(ref.df)),
            "mann_whitney_p": abs(float(our_mw["p_value"]) - float(ref_mw.pvalue)),
        }
        for key, value in errors.items():
            max_abs_error[key] = max(max_abs_error[key], value)
        ok = errors["welch_p"] < 2e-6 and errors["mann_whitney_p"] < 2e-6 and errors["welch_df"] < 0.02
        report["ok"] = bool(report["ok"]) and ok
        report["cases"].append(
            {
                "name": case["name"],
                "n_a": len(a),
                "n_b": len(b),
                "ours": {
                    "welch_t": ours["t"],
                    "welch_df": ours["df"],
                    "welch_p": ours["p_value"],
                    "diff": ours["diff"],
                    "diff_ci95": [ours["diff_ci95_low"], ours["diff_ci95_high"]],
                    "cohens_d": ours["cohens_d"],
                    "hedges_g": ours["hedges_g"],
                    "mann_whitney_p": our_mw["p_value"],
                    "rank_biserial": our_mw["rank_biserial"],
                },
                "scipy": {
                    "welch_t": round(float(ref.statistic), 4),
                    "welch_df": round(float(ref.df), 2),
                    "welch_p": round(float(ref.pvalue), 6),
                    "mann_whitney_p": round(float(ref_mw.pvalue), 6),
                },
                "abs_errors": {key: round(value, 8) for key, value in errors.items()},
                "ok": ok,
            }
        )
    for df in DFS:
        ours = biolab._t_critical(df)
        ref = float(stats.t.ppf(0.975, df))
        error = abs(ours - ref)
        max_abs_error["t_critical"] = max(max_abs_error["t_critical"], error)
        row_ok = error < 1e-6
        report["ok"] = bool(report["ok"]) and row_ok
        report["t_critical"].append(
            {"df": df, "ours": round(ours, 6), "scipy": round(ref, 6), "abs_error": round(error, 9), "ok": row_ok}
        )
    report["max_abs_error"] = {key: round(value, 9) for key, value in max_abs_error.items()}
    out = ROOT / "research" / "biolab_stats_verification.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"BioLab stats verification ok={report['ok']} max_errors={report['max_abs_error']} -> {out}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
