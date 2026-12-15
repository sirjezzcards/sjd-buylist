"""Builds ck-prices.json from Card Kingdom's price list.
Same rules as buildIndex() in index.html: first price per Scryfall ID wins,
lowest price per name + edition."""
import json, re, sys

def norm(s):
    return re.sub(r"\s+", " ", str(s or "").lower()).strip()

src, out = sys.argv[1], sys.argv[2]
raw = json.load(open(src, encoding="utf-8"))
rows = raw if isinstance(raw, list) else raw.get("data", [])
sf, nm, n = {}, {}, 0
for e in rows:
    try:
        p = float(e.get("price_retail"))
    except (TypeError, ValueError):
        continue
    if not p > 0:
        continue
    foil = 1 if str(e.get("is_foil")).lower() == "true" or e.get("is_foil") is True else 0
    etched = 1 if re.search("etched", e.get("variation") or "", re.I) else 0
    n += 1
    if e.get("scryfall_id"):
        k = f"{e['scryfall_id']}|{foil}|{etched}"
        if k not in sf:
            sf[k] = p
    k2 = f"{norm(e.get('name'))}|{norm(e.get('edition'))}|{foil}"
    if k2 not in nm or p < nm[k2]:
        nm[k2] = p
if n < 20000:
    sys.exit(f"Only {n} priced cards found - keeping the old price file.")
created = (raw.get("meta") or {}).get("created_at", "") if isinstance(raw, dict) else ""
json.dump({"created": created, "n": n, "sf": sf, "nm": nm}, open(out, "w", encoding="utf-8"), separators=(",", ":"))
print(f"Wrote {out}: {n} prices, {len(sf)} Scryfall IDs, created {created}")
