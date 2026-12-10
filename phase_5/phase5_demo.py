"""Generate an artificial benchmark, check hand calculations, and draw a dry-run figure."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from phase5_evaluate import evaluate, load


def write(path, header, rows):
    with path.open("w",encoding="utf-8",newline="") as handle:
        w=csv.writer(handle)
        w.writerow(header)
        w.writerows(rows)


def checks(out):
    keys=[("A","Hp(10)"),("B","Hp(10)"),("C","Hp(10)")]
    refs=dict(zip(keys,[("fixture",1.),("fixture",2.),("fixture",0.)]))
    preds=dict(zip(keys,[(1.1,(1.,1.2)),(1.8,(1.5,1.9)),(.1,None)]))
    row=evaluate(refs,preds,.95)[0]
    assert row["n"]==3 and row["positive_reference_n"]==2
    assert abs(row["bias_pct"])<1e-9 and math.isclose(row["sample_sd_pct"],math.sqrt(200))
    assert math.isclose(row["mae_msv"],.4/3) and row["coverage_pct"]==50
    assert evaluate({keys[2]:refs[keys[2]]},{keys[2]:preds[keys[2]]})[0]["bias_pct"] is None
    single=evaluate({keys[0]:refs[keys[0]]},{keys[0]:(1.1,None)})[0]
    assert single["sample_sd_pct"] is None and single["coverage_pct"] is None
    try:
        evaluate(refs,{keys[0]:preds[keys[0]]},.95)
    except ValueError:
        pass
    else:
        raise AssertionError("Mismatched keys accepted")
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/"invalid.csv"
        header=["badge_id","quantity","prediction_msv","lower_msv","upper_msv"]
        for name,rows in {
             "duplicate":[("A","Hp(10)",1,"","")]*2,
             "reversed":[("A","Hp(10)",1,2,1)],
             "non-finite":[("A","Hp(10)","nan","","")],
             "incomplete":[("A","Hp(10)",1,0,"")],
        }.items():
            write(file,header,rows)
            try:
                load(file,False)
            except ValueError:
                pass
            else:
                raise AssertionError(f"Accepted {name}")
    (out/"validation.txt").write_text(
        "PASS: hand-computed error and coverage; zero reference; singleton SD; missing prediction; duplicate keys; invalid or incomplete intervals; non-finite dose.\n")


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    checks(out)
    rng=np.random.default_rng(20261210)
    refs=[]
    models={"Demo A":[],"Demo B":[],"Demo C":[]}
    for cat,qty,n in [("Photon","Hp(10)",15),("Photon","Hp(0.07)",15),
                      ("Beta","Hp(0.07)",15),("Mixed","Hp(10)",15),("Mixed","Hp(0.07)",15)]:
        for i,ref in enumerate(np.geomspace(.5,20,n),1):
            badge=f"{cat}-{i:02d}"
            refs.append((badge,qty,cat,ref))
            for name,bias,sd,width in [("Demo A",.08,.14,None),("Demo B",-.04,.11,None),("Demo C",.03,.09,.16)]:
                point=ref*max(0,1+bias+rng.normal(0,sd))
                lo,hi=(max(0,point-ref*width),point+ref*width) if width else ("","")
                models[name].append((badge,qty,point,lo,hi))
    write(out/"synthetic_references.csv",["badge_id","quantity","category","reference_msv"],refs)
    args=[sys.executable,str(Path(__file__).with_name("phase5_evaluate.py")),str(out/"synthetic_references.csv")]
    for i,(name,rows) in enumerate(models.items(),1):
        path=out/f"synthetic_predictions_{i}.csv"
        write(path,["badge_id","quantity","prediction_msv","lower_msv","upper_msv"],reversed(rows))
        args+=["--prediction",name,str(path)]
    summary=out/"phase5_demo_summary.json"
    subprocess.run(args+["--level",".95","--synthetic","--out",str(summary)],check=True)
    data=json.loads(summary.read_text())["models"]
    fig,axs=plt.subplots(1,2,figsize=(10.4,4.2),layout="constrained")
    def labels(rows): return [r["category"]+"\n"+r["quantity"] for r in rows]
    for j,(name,model) in enumerate(data.items()):
        rows=model["groups"]
        x=np.arange(len(rows))
        axs[0].bar(x+(j-1)*.24,[r["bias_pct"] for r in rows],.23,label=name)
    axs[0].axhline(0,color="#233B50",lw=.8)
    axs[0].set(xticks=x,xticklabels=labels(rows),ylabel="Mean relative error (%)",title="Dose bias")
    axs[0].legend(fontsize=8)
    rr=data["Demo C"]["groups"]
    axs[1].bar(x,[r["coverage_pct"] for r in rr],color="#336B87")
    axs[1].axhline(95,color="#AA5544",ls="--",label="Declared 95%")
    axs[1].set(xticks=x,xticklabels=labels(rr),ylabel="Observed coverage (%)",ylim=(0,109),title="Demo C interval coverage")
    axs[1].legend(fontsize=8)
    for ax in axs: ax.tick_params(axis="x",labelsize=8)
    fig.suptitle("Synthetic dry run — no TLD measurements")
    fig.savefig(out/"phase5_synthetic_evaluation.png",dpi=190)
    plt.close(fig)


if __name__=="__main__":
    main(Path(sys.argv[1]))
