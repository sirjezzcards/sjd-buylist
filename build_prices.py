"""Builds ck-prices.json from Card Kingdom's price list.
Same rules as buildIndex() in buylist.html: first price per Scryfall ID wins,
lowest price per name + edition.

Also flags "slower sellers": cards at $20+ that Card Kingdom itself buys for
less than half its retail price. The buylist pays a lower rate on these.
"""
import json, re, sys

SLOW_MIN = 20       # only cards at this retail price or more can be slower sellers
SLOW_RATIO = 0.5    # slower seller = CK buy price under this share of CK retail

def norm(s):
    return re.sub(r"\s+", " ", str(s or "").lower()).strip()

def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None

src, out = sys.argv[1], sys.argv[2]
raw = json.load(open(src, encoding="utf-8"))
rows = raw if isinstance(raw, list) else raw.get("data", [])
sf, nm, n = {}, {}, 0
slow_sf, nm_slow, by_name = set(), {}, {}
has_buy = 0
for e in rows:
    p = num(e.get("price_retail"))
    if not p or not p > 0:
        continue
    b = num(e.get("price_buy"))
    if b is not None:
        has_buy += 1
    slow = p >= SLOW_MIN and b is not None and b < p * SLOW_RATIO
    foil = 1 if str(e.get("is_foil")).lower() == "true" or e.get("is_foil") is True else 0
    etched = 1 if re.search("etched", e.get("variation") or "", re.I) else 0
    n += 1
    if e.get("scryfall_id"):
        k = f"{e['scryfall_id']}|{foil}|{etched}"
        if k not in sf:
            sf[k] = p
            if slow:
                slow_sf.add(k)
    k2 = f"{norm(e.get('name'))}|{norm(e.get('edition'))}|{foil}"
    if k2 not in nm or p < nm[k2]:
        nm[k2] = p
        nm_slow[k2] = slow
    if p >= SLOW_MIN and b is not None:
        # name-level flag for pasted lists: slow only if every $20+ printing is slow
        kn = f"{norm(e.get('name'))}|{foil}"
        by_name[kn] = by_name.get(kn, True) and slow
if n < 20000:
    sys.exit(f"Only {n} priced cards found - keeping the old price file.")

slow_nm = sorted(k for k, v in nm_slow.items() if v)
slow_names = sorted(k for k, v in by_name.items() if v)
big = sum(1 for v in sf.values() if v >= SLOW_MIN)
if has_buy < n * 0.5 or (big and len(slow_sf) > big * 0.4):
    # buy prices missing or look wrong - don't flag anything rather than flag everything
    print(f"Buy prices look off ({has_buy} of {n} have one, {len(slow_sf)} of {big} $20+ flagged) - no slower sellers flagged.")
    slow_sf, slow_nm, slow_names = set(), [], []

created = (raw.get("meta") or {}).get("created_at", "") if isinstance(raw, dict) else ""
json.dump({"created": created, "n": n, "sf": sf, "nm": nm,
           "slow": {"sf": sorted(slow_sf), "nm": slow_nm, "names": slow_names}},
          open(out, "w", encoding="utf-8"), separators=(",", ":"))
print(f"Wrote {out}: {n} prices, {len(sf)} Scryfall IDs, created {created}; "
      f"slower sellers: {len(slow_sf)} printings, {len(slow_names)} names")
