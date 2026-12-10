"""Phase 3 certificate audit and Eq. (19) reproduction. Inputs stay local."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from openpyxl import load_workbook


def ratios(values):
    """Compute R1–R10 from the four positive element responses. [1]"""
    charges = np.asarray(values, dtype=float)
    if charges.shape[-1:] != (4,) or not np.all(np.isfinite(charges) & (charges > 0)):
        raise ValueError("Equation (19) requires four finite, positive inputs per badge")
    a, b, c, d = np.moveaxis(charges, -1, 0)
    logs = np.moveaxis(np.log(charges), -1, 0)
    l1, l2, l3, l4 = logs
    return np.stack((l1-l2, l1-l3, l1-l4, l2-l3, l2-l4, l3-l4,
                     (a/b)*(a/c), b/c, c/b, (d/b)*(d/c)), axis=-1)


def summary(values):
    v = np.asarray(values)
    return {"n":len(v), "bias_pct":float(v.mean()), "sd_pct":float(v.std(ddof=1)),
            "mae_pct":float(np.abs(v).mean()), "max_abs_pct":float(np.abs(v).max())}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("certificate_csv", type=Path,
                     help="Local transcription with barcode, beam, deep, shallow, expanded_pct columns")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    w = load_workbook(args.original, data_only=True, read_only=True)
    raw = list(w["DATA"].values)[1:]
    readings = {str(int(r[9])):r for r in raw}
    # Join the certificate to the workbook by barcode, independent of row order. [2]
    selected = {str(int(r[2])) for r in list(w["판독결과"].values)[1:]}
    with args.certificate_csv.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(selected) == 18
    assert len(readings) == len(raw)
    assert {r["barcode"] for r in rows} == selected
    x = np.array([readings[r["barcode"]][17:21] for r in rows])
    r = ratios(x)
    for k in (0.1, 2, 5):
        np.testing.assert_allclose(ratios(x*k),r,rtol=1e-12,atol=1e-12)
    np.testing.assert_allclose(ratios(np.ones(4)),[0]*6+[1]*4)
    np.testing.assert_allclose(r[:,7]*r[:,8],1)
    np.testing.assert_allclose(r[:,3], np.log(x[:,1]/x[:,2]))
    np.testing.assert_allclose(r[:,5], np.log(x[:,2]/x[:,3]))
    results = {}
    for beam in dict.fromkeys(row["beam"] for row in rows):
        group = [row for row in rows if row["beam"] == beam]
        assert len(group) == 3
        result = {"expanded_reference_pct":float(group[0]["expanded_pct"])}
        for col, j in (("deep",16),("shallow",15)):
            # A dash in the certificate means this dose quantity is unavailable. [2]
            if not group[0][col]:
                assert all(not row[col] for row in group)
                result[col] = None
                continue
            measured = np.array([readings[row["barcode"]][j] for row in group])
            reference = np.array([float(row[col]) for row in group])
            # Report descriptive vendor bias against the certificate. [3]
            result[col] = {"reference_msv":float(reference[0]),
                           "vendor_mean_msv":float(measured.mean()),
                           **summary(100*(measured/reference-1))}
        results[beam] = result
    # Output contains aggregate data only. No barcode, individual reading or source path.
    payload = {"original_sha256": hashlib.sha256(args.original.read_bytes()).hexdigest(),
               "matched_badges":len(selected), "valid_ratios":int(r.size), "groups":results}
    args.out.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
