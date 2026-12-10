"""Build and audit the proposed round-2 TLD design. No measured data are generated."""
from collections import Counter
from pathlib import Path
import argparse
import csv
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import chi2


def make_design(scenario, total):
    records = []
    def add(group, beam, n, quantity="", dose=None, ratio=None, angle=None):
        component, cs = (None,None)
        if ratio:
            a,b = ratio
            component = dose*a/(a+b)
            cs = dose*b/(a+b)
        records.append(dict(group=group, beam=beam, n=n, quantity=quantity,
            target_msv=dose, target_to_cs_ratio=":".join(map(str,ratio)) if ratio else "",
            target_component_msv=component, cs_component_msv=cs, angle_abs_deg=angle))
    full=scenario=="full"
    for beam,n in ([("Cs-137",15),("M60",10)] if full else [("Cs-137",9),("M150",3)]):
        add("Repeatability",beam,n,"Hp(10)",5)
    for beam in (["Cs-137","M30","M150"] if full else ["Cs-137"]):
        for dose in ([.5,1,20] if full else [.5,20]):
            add("Linearity",beam,2,"Hp(10)",dose)
    for beam in ("M60","M150","Sr-90/Y-90"):
        quantity="Hp(0.07)" if beam.startswith("Sr") else "Hp(10)"
        ratios=([(1,1),(3,1),(6,1)] if quantity=="Hp(0.07)" else [(1,3),(1,1),(3,1)]) if full else [(1,1)]
        for ratio in ratios:
            add("Mixed field",beam+" + Cs-137",2,quantity,total,ratio)
    for beam in ("Cs-137","M150"):
        for angle in (40,60):
            add("Angle",beam,2,"Hp(10)",angle=angle)
    add("Controls","Unirradiated",10 if full else 5)
    return records

def verify(rows, scenario):
    assert sum(r["n"] for r in rows)=={"full":79,"minimum":35}[scenario]
    assert len({tuple(r.values()) for r in rows})==len(rows)
    for r in rows:
        if r["group"]=="Mixed field":
            a,b=map(int,r["target_to_cs_ratio"].split(":"))
            x,y=r["target_component_msv"],r["cs_component_msv"]
            assert np.isclose(x+y,r["target_msv"])
            assert np.isclose(x/y,a/b)
        if r["group"]=="Angle": assert r["target_msv"] is None
    levels={}
    for r in rows:
        if r["group"] in {"Repeatability","Linearity"}:
            levels.setdefault(r["beam"],set()).add(r["target_msv"])
    # A slope can be estimated at >=2 levels, curvature needs >=3.
    return {beam:sorted(ds) for beam,ds in levels.items()}

def sigma_ci(n):
    df=n-1
    return [float(np.sqrt(df/chi2.ppf(q,df))) for q in (.975,.025)]

def write_csv(path, rows):
    with path.open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--mix-total-msv",type=float,default=2.,
                        help="Planning scenario only")
    args=parser.parse_args()
    if not np.isfinite(args.mix_total_msv) or args.mix_total_msv<=0:
        parser.error("--mix-total-msv must be finite and positive")
    args.out.mkdir(parents=True,exist_ok=True)
    counts={}
    levels={}
    for scenario in ("full","minimum"):
        rows=make_design(scenario,args.mix_total_msv)
        levels[scenario]=verify(rows,scenario)
        counts[scenario]=dict(Counter(r["group"] for r in rows))
        counts[scenario]={g:sum(r["n"] for r in rows if r["group"]==g) for g in counts[scenario]}
        write_csv(args.out/f"round2_{scenario}_design.csv",rows)
    ci={n:sigma_ci(n) for n in (2,3,5,9,10,15)}
    result={"scenarios":counts,"single_field_levels_msv":levels,
            "mix_total_scenario_msv":args.mix_total_msv,"sd_ci95_multipliers":ci}
    (args.out/"phase4_summary.json").write_text(json.dumps(result,indent=2)+"\n")
    fig,axs=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    cats=list(counts["full"])
    for j,(k,c) in enumerate(zip(counts,("#336B87","#AE6451"))):
        v=[counts[k][g] for g in cats]
        b=axs[0].barh(np.arange(len(v))+.32*j,v,.3,label=f"{k} (n={sum(v)})",color=c)
        axs[0].bar_label(b,padding=2)
    axs[0].set(yticks=np.arange(len(cats))+.16,yticklabels=cats,xlim=(0,30),xlabel="Planned badges",title="Round 2 allocation")
    axs[0].invert_yaxis()
    axs[0].legend()
    x=list(ci)
    axs[1].vlines(x,[ci[n][0] for n in x],[ci[n][1] for n in x],color="#336B87",linewidth=3)
    axs[1].scatter(x,np.ones(len(x)),color="#AE6451",zorder=2)
    axs[1].axhline(1,color="#AE6451",lw=.7)
    axs[1].set(xticks=x,yscale="log",xlabel="Independent badges in one condition",ylabel="95% CI multiplier × observed SD",title="Precision of SD under normality")
    axs[1].grid(axis="y",alpha=.23)
    fig.savefig(args.out/"phase4_allocation_precision.png",dpi=200)
    plt.close(fig)
    full=[r for r in make_design("full",args.mix_total_msv) if r["group"]=="Mixed field"]
    fig,axs=plt.subplots(1,2,figsize=(10,3.5),layout="constrained")
    for ax,qty,title in zip(axs,["Hp(10)","Hp(0.07)"],["Photon components","Beta and photon components"]):
        rr=[r for r in full if r["quantity"]==qty]
        x=list(range(len(rr)))
        a=[r["target_component_msv"] for r in rr]
        b=[r["cs_component_msv"] for r in rr]
        ax.bar(x,a,label="X ray or beta",color="#336B87")
        ax.bar(x,b,bottom=a,label="Cs-137",color="#AE6451")
        labels=[r["beam"].split(" + ")[0]+"\n"+r["target_to_cs_ratio"] for r in rr]
        ax.set(xticks=x,xticklabels=labels,ylabel=qty+" (mSv)",title=title,ylim=(0,args.mix_total_msv*1.25))
        ax.legend(fontsize=8,ncols=2,loc="upper center")
    fig.savefig(args.out/"phase4_mix_scenario.png",dpi=200)
    plt.close(fig)
    print(json.dumps(result))

if __name__=="__main__":
    main()
