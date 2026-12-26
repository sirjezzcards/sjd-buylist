"""Writes market/stock.json: Card Kingdom price and stock per condition for listed cards.
Each entry: [NM price, NM qty, EX price, EX qty, VG price, VG qty, G price, G qty]."""
import json, re, sys

src, inv_path, out = sys.argv[1:4]
raw = json.load(open(src, encoding="utf-8"))
want = {c["sf"] for c in json.load(open(inv_path, encoding="utf-8"))["cards"] if c.get("sf")}

def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0

res = {}
for e in raw.get("data", []):
    sid, cv = e.get("scryfall_id"), e.get("condition_values")
    if sid not in want or not cv:
        continue
    foil = 1 if str(e.get("is_foil")).lower() == "true" else 0
    etched = 1 if re.search("etched", e.get("variation") or "", re.I) else 0
    row = []
    for g in ("nm", "ex", "vg", "g"):
        row += [num(cv.get(g + "_price")), int(num(cv.get(g + "_qty")))]
    res.setdefault(f"{sid}|{foil}|{etched}", row)   # first per ID wins, as build_prices.py
if len(res) < len(want) * 0.5:
    sys.exit(f"Only {len(res)} of {len(want)} cards had condition data - keeping the old file.")
json.dump({"created": raw.get("meta", {}).get("created_at", ""), "sf": res},
          open(out, "w"), separators=(",", ":"))
oos = sum(1 for r in res.values() if r[1] == 0)
print(f"Wrote {out}: {len(res)} printings, {oos} out of stock in NM")
