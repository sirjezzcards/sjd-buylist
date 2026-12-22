"""Builds ck-text-daily.json: Card Kingdom NM prices by set code + collector number and by card name.

  python3 build_text.py AllIdentifiers.json.xz ck-prices.json ck-text-daily.json

Same shape as ck-text.json (which was built once by hand on 4 Dec 2026 and is not refreshed):
  p  {"<set code>|<number>": [rarity letter, non-foil price, foil price, etched price]}   (trailing blanks dropped)
  n  {"<card name, lower case>": [rarity letter, cheapest non-foil printing, cheapest foil printing]}
Prices come from ck-prices.json (built just before this in the daily job); MTGJSON's AllIdentifiers gives
each Scryfall id its set code, number, name and rarity. Name prices ignore printings that are not
tournament legal (World Championship decks, Collectors' Edition, 30th Anniversary).
Used by the public calculator for pasted lists (since 22 Dec 2026; ck-text.json is only its fallback) and by
the SJD hub's "Price a buy" tab.
"""
import ijson, json, lzma, re, sys, datetime

IDS, CK, OUT = sys.argv[1:4]
NOT_LEGAL = set("wc97 wc98 wc99 wc00 wc01 wc02 wc03 wc04 ptc ced cei 30a".split())
norm = lambda s: re.sub(r"\s+", " ", str(s or "").lower()).strip()

src = json.load(open(CK, encoding="utf-8"))
sf = src["sf"]
by_id = {}
for k, v in sf.items():
    sid, foil, etched = k.split("|")
    slot = 2 if etched == "1" else 1 if foil == "1" else 0
    by_id.setdefault(sid, [None, None, None])[slot] = v

p, n = {}, {}
with lzma.open(IDS, "rb") as f:
    for uuid, v in ijson.kvitems(f, "data", use_float=True):
        sid = (v.get("identifiers") or {}).get("scryfallId")
        pr = by_id.get(sid)
        if not pr:
            continue
        code, num = str(v.get("setCode") or "").lower(), str(v.get("number") or "").lower()
        rar = (str(v.get("rarity") or "")[:1].lower() or "u")
        if code and num:
            e = p.setdefault(code + "|" + num, [rar, None, None, None])
            for i in range(3):
                if pr[i] is not None and e[i + 1] is None:
                    e[i + 1] = pr[i]
        if code in NOT_LEGAL:
            continue
        e = n.setdefault(norm(v.get("name")), [rar, None, None])
        for i, x in ((1, pr[0]), (2, pr[1] if pr[1] is not None else pr[2])):
            if x is not None and (e[i] is None or x < e[i]):
                e[i] = x

# A two-faced card is also listed under its front face alone ("delver of secrets"), as the hand-built file did,
# so a pasted list matches whichever way it writes the name. A real card with that exact name keeps its own entry.
for k in list(n):
    if " // " in k:
        front = k.split(" // ")[0]
        if front and front not in n:
            n[front] = n[k]

def trim(e):
    while len(e) > 2 and e[-1] is None:
        e.pop()
    return e

out = {"created": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), "prices": src.get("created"),
       "p": {k: trim(e) for k, e in sorted(p.items())}, "n": {k: trim(e) for k, e in sorted(n.items()) if k}}
if len(out["p"]) < 50000 or len(out["n"]) < 20000:
    sys.exit(f"too few cards matched ({len(out['p'])} printings, {len(out['n'])} names): keeping yesterday's file")
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"{OUT}: {len(out['p'])} printings, {len(out['n'])} names, prices from {out['prices']}")
