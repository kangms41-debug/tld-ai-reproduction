"""Audit Phase 4 design capacity and exercise a lack-of-fit test on synthetic data."""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import f


def read_conditions(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def linearity_capacity(rows):
    levels = defaultdict(list)
    for row in rows:
        if row["group"] in {"Linearity", "Repeatability"}:
            levels[row["beam"]].extend([float(row["target_msv"])] * int(row["n"]))
    return {
        beam: {"n": len(ds), "levels_msv": sorted(set(ds)),
               "pure_error_df": len(ds) - len(set(ds)),
               "lack_of_fit_df": max(0, len(set(ds)) - 2)}
        for beam, ds in levels.items()
    }, levels


def lack_of_fit(x, y):
    unique = np.unique(x)
    df_lof, df_pe = len(unique) - 2, len(x) - len(unique)
    if df_lof <= 0 or df_pe <= 0:
        raise ValueError("Need three dose levels and replicates")
    design = np.column_stack((np.ones(len(x)), x))
    fitted = design @ np.linalg.lstsq(design, y, rcond=None)[0]
    pe = sum(np.sum((y[x == u] - y[x == u].mean()) ** 2) for u in unique)
    residual = np.sum((y - fitted) ** 2)
    if pe <= 0:
        raise ValueError("Within-level variance must be positive")
    ratio = max(0, residual - pe) / df_lof / (pe / df_pe)
    return float(f.sf(ratio, df_lof, df_pe))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design_folder", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    all_capacity, demos = {}, {}
    scenario_rows = {}
    for name in ("full", "minimum"):
        rows = read_conditions(args.design_folder / f"round2_{name}_design.csv")
        scenario_rows[name] = rows
        capacity, levels = linearity_capacity(rows)
        all_capacity[name] = capacity
        x = np.asarray(levels["Cs-137"])
        error = np.random.default_rng(42).normal(0, 1, len(x))
        linear = 15 + 36*x + error
        curved = linear + .5*x*x
        p_linear, p_curved = lack_of_fit(x, linear), lack_of_fit(x, curved)
        assert p_curved < p_linear
        demos[name] = {"linear_example_p": p_linear, "curved_example_p": p_curved}

    beta_ratios = [tuple(map(int, r["target_to_cs_ratio"].split(":")))
                   for r in scenario_rows["full"]
                   if r["group"] == "Mixed field" and r["beam"].startswith("Sr")]
    floors = [.10, .25, .50]
    thresholds = {f"{a}:{b}": {str(c):float(c*(a+b)/b) for c in floors} for a,b in beta_ratios}
    for a,b in beta_ratios:
        for c in floors:
            assert np.isclose(thresholds[f"{a}:{b}"][str(c)]*b/(a+b),c)
    result = {"capacity":all_capacity,"synthetic_code_check":demos,
              "minimum_total_msv_for_hypothetical_cs_floors":thresholds}
    (args.out/"phase4_followup.json").write_text(json.dumps(result,indent=2)+"\n")

    fig, axes = plt.subplots(1,2,figsize=(10.1,3.8),layout="constrained")
    beams = ["Cs-137","M30","M60","M150"]
    labels = list(thresholds)
    for j,(scenario,color) in enumerate(zip(all_capacity,["#336B87","#AE6451"])):
        y = [len(all_capacity[scenario].get(b,{}).get("levels_msv",[])) for b in beams]
        axes[0].bar(np.arange(4)+(j-.5)*.34,y,.34,label=scenario,color=color)
    axes[0].axhline(3,color="#555",ls="--",label="3 levels")
    axes[0].set(xticks=range(4),xticklabels=beams,ylabel="Distinct dose levels",title="Single-field linearity coverage",ylim=(0,4.7))
    for c,color in zip(floors,["#336B87","#AE6451","#687D54"]):
        axes[1].plot(labels,[thresholds[l][str(c)] for l in labels],"o-",color=color,label=f"Cs floor {c:.2f}")
    axes[1].set(xlabel="Beta : Cs dose ratio",ylabel="Minimum total Hp(0.07) (mSv)",title="Hypothetical Cs delivery constraints")
    for ax in axes:
        ax.grid(axis="y",alpha=.24)
        ax.legend(fontsize=8)
    fig.savefig(args.out/"phase4_followup_sensitivity.png",dpi=190)
    print(json.dumps(result))

if __name__=="__main__":
    main()
