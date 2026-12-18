"""Builds demand.json: how quickly each card sells and whether the market supports
Card Kingdom's price. Runs nightly in GitHub Actions after ck-prices.json is built.

Inputs (downloaded by the workflow):
  AllPrices.json.xz       MTGJSON, ~90 days of daily TCGplayer / Card Kingdom / Cardmarket prices
  AllIdentifiers.json.xz  MTGJSON, maps its card IDs to Scryfall and Cardmarket IDs
  cm_guide.json           Cardmarket's daily price guide (recent sale averages)
  ck-prices.json          this site's Card Kingdom prices (what the buylist pays from)

Signals per printing (only cards Card Kingdom sells for $10 or more):
  speed  How many of the last 30 days the TCGplayer and Cardmarket prices moved.
         Those prices only move when copies sell, so it's a stand-in for number of sales.
         fast = 30+ price-moving days across both, steady = 15-29, slow = under 15.
  price  TCGplayer market price as a share of Card Kingdom's price.
         strong = 70%+, ok = 55-69%, weak = under 55% (tends to sell below our usual price).
  trend  TCGplayer price change over ~90 days.
  flag   g = fast, strong and not falling. r = slow, weak, or down 20%+ (never for fast sellers). a = everything else.

Backtested on SJD's eBay sales (Oct-Dec 2026): fast sold 21%, steady 12%, slow 6% of copies;
weak-price cards sold for about 30% less relative to Card Kingdom than strong ones.
"""
import ijson, json, lzma, sys, datetime

PRICES, IDS, CM, CK, OUT = sys.argv[1:6]
MIN_CK = 10
EUR_USD = 1.17   # rough rate, only used when there's no TCGplayer price

def series_feats(s):
    ds = sorted(s)
    v = [s[d] for d in ds]
    tail = v[-31:]
    return {
        "now": v[-1], "first": v[0],
        "ch30": sum(1 for i in range(1, len(tail)) if abs(tail[i] - tail[i - 1]) > 1e-9),
    }

ck = json.load(open(CK, encoding="utf-8"))["sf"]
want = {k.split("|")[0] for k, p in ck.items() if p >= MIN_CK}

# MTGJSON uuid -> (scryfall id, cardmarket id); also set code, number and name per Scryfall id,
# so pasted lists (Moxfield) without Scryfall IDs can be matched too.
ck_sf = {k.split("|")[0] for k in ck}
ids, meta = {}, {}
with lzma.open(IDS, "rb") as f:
    for uuid, v in ijson.kvitems(f, "data", use_float=True):
        i = v.get("identifiers") or {}
        sf = i.get("scryfallId")
        if sf in ck_sf and sf not in meta:
            meta[sf] = (str(v.get("setCode") or "").lower(), str(v.get("number") or "").lower(), str(v.get("name") or ""))
        if sf in want:
            ids[uuid] = (sf, str(i.get("mcmId") or ""))

feats = {}
with lzma.open(PRICES, "rb") as f:
    for uuid, v in ijson.kvitems(f, "data", use_float=True):
        if uuid not in ids:
            continue
        paper = v.get("paper") or {}
        rec = {}
        for prov, short in (("tcgplayer", "tc"), ("cardmarket", "cm")):
            r = (paper.get(prov) or {}).get("retail") or {}
            for fin in ("normal", "foil", "etched"):
                if r.get(fin):
                    rec[short + fin[0]] = series_feats(r[fin])
        feats[uuid] = rec

guide = {str(p["idProduct"]): p for p in json.load(open(CM, encoding="utf-8"))["priceGuides"]}

out = {}
for uuid, (sf, mcm) in ids.items():
    rec = feats.get(uuid, {})
    g = guide.get(mcm, {})
    for fin, key in (("n", f"{sf}|0|0"), ("f", f"{sf}|1|0"), ("e", f"{sf}|1|1")):
        p = ck.get(key)
        if not p or p < MIN_CK:
            continue
        tc, cm = rec.get("tc" + fin), rec.get("cm" + fin)
        sx = "" if fin == "n" else "-foil"
        a30 = g.get("avg30" + sx)
        if not tc and not cm:
            out[key] = ["n"]
            continue
        moves = (tc["ch30"] if tc else 0) + (cm["ch30"] if cm else 0)
        if not tc or not cm:
            moves *= 2
        speed = "fast" if moves >= 30 else "steady" if moves >= 15 else "slow"
        if tc:
            ratio = tc["now"] / p
            price = "strong" if ratio >= 0.70 else "ok" if ratio >= 0.55 else "weak"
            trend = tc["now"] / tc["first"] - 1 if tc["first"] else 0
        else:
            ratio = cm["now"] * EUR_USD / p
            price = "strong" if ratio >= 0.60 else "ok" if ratio >= 0.45 else "weak"
            trend = cm["now"] / cm["first"] - 1 if cm["first"] else 0
        # Fast sellers are never red: a falling price (usually a reprint) or a low TCGplayer price
        # matters less when the card moves quickly. They're green only if the price also holds up.
        if speed == "fast":
            flag = "g" if price == "strong" and trend > -0.10 else "a"
        elif speed == "slow" or price == "weak" or trend <= -0.20:
            flag = "r"
        else:
            flag = "a"
        out[key] = [flag, {"fast": "f", "steady": "m", "slow": "s"}[speed], round(ratio * 100), round(trend * 100), moves,
                    round(tc["now"], 2) if tc else None, round(a30, 2) if a30 else None]

def norm(x):
    return " ".join(str(x).lower().split())

# set|number|foil|etched -> same signals (for "1 Sol Ring (CMM) 400 *F*" style lines)
by_code = {}
# name|foil -> signals of the cheapest printing, matching how the buylist prices name-only lines
cheapest = {}
for key, price in ck.items():
    sf, foil, et = key.split("|")
    m = meta.get(sf)
    if not m:
        continue
    code, num, name = m
    if code and num and key in out:
        by_code[f"{code}|{num}|{foil}|{et}"] = key
    for nm in {norm(name), norm(name.split(" // ")[0])}:
        nk = f"{nm}|{foil}"
        if nk not in cheapest or price < cheapest[nk][0]:
            cheapest[nk] = (price, key)
by_name = {nk: key for nk, (price, key) in cheapest.items() if key in out}

if len(out) < 2000:
    sys.exit(f"Only {len(out)} cards scored - keeping the old demand file.")
json.dump({"created": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"),
           "fields": ["flag", "speed (f=fast, m=steady, s=slow)", "tcg_pct_of_ck", "trend90_pct", "price_moves_30d", "tcg_usd", "cm_avg30_eur"],
           "d": out, "p": by_code, "n": by_name}, open(OUT, "w", encoding="utf-8"), separators=(",", ":"))
c = {}
for v in out.values():
    c[v[0]] = c.get(v[0], 0) + 1
print(f"Wrote {OUT}: {len(out)} cards, flags {c}, {len(by_code)} set+number keys, {len(by_name)} name keys")
