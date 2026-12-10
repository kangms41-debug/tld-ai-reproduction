"""Evaluate frozen TLD predictions against an independently held reference CSV."""
import argparse
import csv
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean, stdev

QUANTITIES = {"Hp(10)", "Hp(0.07)"}


def field_number(text):
    value = float(text)
    if not math.isfinite(value) or value < 0:
        raise ValueError("Dose and interval values must be finite and nonnegative")
    return value


def load(path, reference):
    required = {"badge_id", "quantity"} | ({"category", "reference_msv"}
               if reference else {"prediction_msv", "lower_msv", "upper_msv"})
    indexed = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        if rows.fieldnames is None or not required.issubset(rows.fieldnames):
            raise ValueError(f"Missing columns in {path.name}")
        for row in rows:
            key = (row["badge_id"].strip(), row["quantity"].strip())
            if not key[0] or key[1] not in QUANTITIES or key in indexed:
                raise ValueError(f"Invalid or duplicate key in {path.name}")
            if reference:
                category = row["category"].strip()
                if not category:
                    raise ValueError("Reference category is required")
                indexed[key] = (category, field_number(row["reference_msv"]))
            else:
                value = field_number(row["prediction_msv"])
                lo, hi = row["lower_msv"].strip(), row["upper_msv"].strip()
                if bool(lo) != bool(hi):
                    raise ValueError("Supply both interval endpoints or neither")
                interval = (field_number(lo), field_number(hi)) if lo else None
                if interval is not None and interval[0] > interval[1]:
                    raise ValueError("Reversed interval")
                indexed[key] = (value, interval)
    if not indexed:
        raise ValueError(f"No records in {path.name}")
    return indexed


def summarize(records, coverage_level):
    signed = [pred-ref for ref,pred,_ in records]
    rel = [(pred-ref)/ref for ref,pred,_ in records if ref>0]
    bias = mean(rel) if rel else None
    scatter = stdev(rel) if len(rel)>1 else None
    intervals = [(ref, bounds) for ref,_,bounds in records if bounds is not None]
    if intervals and coverage_level is None:
        raise ValueError("Specify the declared interval level")
    k = sum(lo<=ref<=hi for ref,(lo,hi) in intervals)
    return {
        "n": len(records), "positive_reference_n":len(rel),
        "zero_reference_n":len(records)-len(rel),
        "bias_pct":100*bias if bias is not None else None,
        "sample_sd_pct":100*scatter if scatter is not None else None,
        "mae_msv":mean(map(abs,signed)),
        "rmse_msv":math.sqrt(mean(e*e for e in signed)),
        "mape_pct":100*mean(map(abs,rel)) if rel else None,
        "abs_bias_plus_sd_pct":100*(abs(bias)+scatter) if scatter is not None else None,
        "interval_n":len(intervals), "interval_hits":k,
        "coverage_pct":100*k/len(intervals) if intervals else None,
        "mean_interval_width_msv":mean(hi-lo for _,(lo,hi) in intervals) if intervals else None,
    }


def evaluate(refs, predictions, level=None):
    if set(refs) != set(predictions):
        missing=set(refs)-set(predictions)
        extra=set(predictions)-set(refs)
        raise ValueError(f"Prediction key mismatch: {len(missing)} missing, {len(extra)} extra")
    groups=defaultdict(list)
    for key in sorted(refs):
        category,ref=refs[key]
        pred,bounds=predictions[key]
        groups[(category,key[1])].append((ref,pred,bounds))
    return [{"category":cat,"quantity":qty,**summarize(rows,level)}
            for (cat,qty),rows in sorted(groups.items())]


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference",type=Path)
    cli.add_argument("--prediction",nargs=2,action="append",required=True,metavar=("NAME","CSV"))
    cli.add_argument("--level",type=float,help="Common declared interval level, e.g. 0.95")
    cli.add_argument("--synthetic",action="store_true",help="Mark a synthetic dry run")
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    if args.level is not None and not 0<args.level<1:
        cli.error("--level must be between 0 and 1")
    if len({name for name,_ in args.prediction})!=len(args.prediction):
        cli.error("Model names must be unique")
    refs=load(args.reference,True)
    models={}
    for name,file in args.prediction:
        p=Path(file)
        models[name]={"input_sha256":sha(p),"groups":evaluate(refs,load(p,False),args.level)}
    result={"synthetic":args.synthetic,"reference_sha256":sha(args.reference),
            "declared_interval_level":args.level,"models":models}
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
