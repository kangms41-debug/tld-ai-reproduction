"""Compare the published Table 9 to local first-round TLD records and summarize historical CSVs."""
import argparse
import csv
import json
from pathlib import Path
import re
import unicodedata

import numpy as np
from openpyxl import load_workbook
from pypdf import PdfReader

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("research_folder", type=Path)
cli.add_argument("--out", type=Path, required=True)
args = cli.parse_args()
root = args.research_folder
thesis = next(p for p in root.glob("*.pdf")
              if unicodedata.normalize("NFC", p.name).startswith("최종_세종"))
raw = next(root.rglob("20240904*.xlsx"))
readings = PdfReader(thesis).pages[70].extract_text()
start = readings.index("M30")
# Table labels contain digits. Remove them before reading numerical columns.
tail = readings[start:]
for label in ("M30", "M60", "M100", "M150", "137Cs", "90Sr/90Y"):
    tail = tail.replace(label, " ")
published = np.array([float(v) for v in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])", tail)][:108])
assert len(published) == 108
published = published.reshape(18, 6)
w = load_workbook(raw, data_only=True, read_only=True)
data = {r[9]: r for r in list(w["DATA"].values)[1:]}
rows = list(w["판독결과"].values)[1:]
corrected = np.array([[*data[r[2]][17:21], *data[r[2]][15:17][::-1]] for r in rows])
pair_matches = np.isclose(published[:, None, :], corrected[None, :, :], atol=5e-5, rtol=0)
row_links = pair_matches.all(axis=2)
assert np.all(row_links.sum(axis=0) == 1) and np.all(row_links.sum(axis=1) == 1)
indices = row_links.argmax(axis=1)
corrected = corrected[indices]
match = np.isclose(published, corrected, atol=5e-5, rtol=0)
groups = []
for i, label in enumerate(("M30","M60","M100","M150","Cs-137","Sr-90/Y-90")):
    sample = corrected[3*i:3*i+3]
    cv = 100*sample[:, :4].std(axis=0, ddof=1)/sample[:, :4].mean(axis=0)
    groups.append({"beam": label, "n":len(sample),"cv_pct":cv.tolist(),
                   "vendor_deep_mean":sample[:,4].mean(),"vendor_skin_mean":sample[:,5].mean()})
historical = {}
for day in (10,11,14):
    path = next(root.glob(f"Day_{day}_*.csv"))
    with path.open(encoding="utf-8-sig",newline="") as f:
        historical[str(day)] = list(csv.DictReader(f))
result = {"matched_rows":int(match.all(axis=1).sum()),"matched_cells":int(match.sum()),
          "same_order_rows":int(np.sum(indices == np.arange(len(indices)))),"groups":groups,"historical":historical}
args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
