"""Re-prices inventory/cards.json from Card Kingdom (ck-prices.json) and each card's eBay net.

Pricing (Dec 2026):
- Start from "e" + 5% (trade-in moves stock with no cash): "e" is what the card nets on eBay
  after fees and postage (set by site_inventory.py
  from the eBay list price: 10.34% fee incl. postage, 33c, $2.25 postage cost, $6 tracked for $50+;
  cards with $2.49 buyer-paid postage include that postage; playsets divided per card).
- Cap: 1.75x CK.
- Floors (win over the cap): 1.05x CK for every card (1.1x CK when the price is under $10); 1.2x CK for Secret Lair and special cards
  (Reserved List, Retro Artifacts schematics, Kaladesh Inventions, Amonkhet Invocations,
  Expeditions, Special Guests, serialized); 1.5x CK for Reserved List cards with CK NM $40+.
- CK = CK NM less 10% per condition step (SP/LP -10%, MP -20%, HP -30%, Damaged -40%).
- Rounding: $10+ up to the next 50c; under $10 up to the next 25c.
- Minimum price: $1 for rares, mythics and other rare-or-better cards; 75c for commons/uncommons.
Cards with no CK price use the eBay net alone; cards with no eBay net use the old CK rule."""
import json, math, os, sys

EBAY_UPLIFT, FEE_CAP, FLOOR, FLOOR_SMALL, SMALL_UNDER, FLOOR_SPECIAL, FLOOR_RL, RL_MIN_CK = 1.05, 1.75, 1.05, 1.1, 10, 1.2, 1.5, 40
MIN_RARE, MIN_OTHER = 1.0, 0.75
LOW_RARITIES = {"common", "uncommon"}
OLD_REGULAR, OLD_SPECIAL = 1.15, 1.25
COND = {"NM": 1.0, "SP/LP": 0.9, "LP": 0.9, "SP": 0.9, "MP": 0.8, "HP": 0.7, "DMG": 0.6, "Damaged": 0.6}
SPECIAL_SETS = {"sld", "slp", "slc", "slu", "slx", "mps", "mp2", "exp", "zne", "spg"}

def rnd(v, lo=1.0):
    if v >= 10:                            # $10+: up to the next 50c
        return math.ceil(v * 2 - 1e-9) / 2
    return max(lo, math.ceil(v * 4 - 1e-9) / 4)    # under $10: up to the next 25c, minimum lo

def min_price(c):
    return MIN_OTHER if str(c.get("r", "")).lower() in LOW_RARITIES else MIN_RARE

def is_special(c):
    s, cn = c.get("s", "").lower(), str(c.get("cn", ""))
    if c.get("rl"):
        return True
    if s in SPECIAL_SETS or "secret lair" in c.get("sn", "").lower():
        return True
    if s == "brr" and cn.isdigit() and int(cn) >= 64:   # schematic versions
        return True
    if "serial" in c.get("t", "").lower() or cn.endswith("z"):
        return True
    return False

def site_price(c, ck_nm):
    """c: card dict with "e" (eBay net per card, AUD), "c" condition, "rl"; ck_nm: CK NM price or 0."""
    ck = (ck_nm or 0) * COND.get(c.get("c", "NM"), 1.0)
    e = c.get("e")
    if e is None:                                         # no eBay figure: old rule
        return rnd(ck * (OLD_SPECIAL if is_special(c) else OLD_REGULAR)) if ck else c.get("p", 1.0)
    v = e * EBAY_UPLIFT
    if ck:
        v = min(v, FEE_CAP * ck)
        if c.get("rl") and ck_nm >= RL_MIN_CK: fl = FLOOR_RL
        elif is_special(c): fl = FLOOR_SPECIAL
        else: fl = FLOOR
        v = max(v, fl * ck)
        if v < SMALL_UNDER: v = max(v, FLOOR_SMALL * ck)   # small cards: 1.1x CK minimum
    return rnd(v, min_price(c))

def ck_lookup(sf, c):
    sid = c.get("sf")
    if not sid: return None
    f = 1 if c.get("f") else 0
    et = 1 if "etched" in c.get("t", "").lower() else 0
    for k in (f"{sid}|{f}|{et}", f"{sid}|{f}|{1 - et}"):
        if k in sf: return sf[k]
    return None

if __name__ == "__main__":
    inv_path, ck_path = sys.argv[1], sys.argv[2]
    inv = json.load(open(inv_path, encoding="utf-8"))
    ck = json.load(open(ck_path, encoding="utf-8"))
    done = kept = 0
    for c in inv["cards"]:
        if c.get("x"):            # manual eBay entries (bundles, sealed): price follows eBay
            kept += 1; continue
        price = ck_lookup(ck["sf"], c)
        if price or c.get("e") is not None:
            c["p"] = site_price(c, price or 0)
            c["sp"] = is_special(c)
            done += 1
        else:
            kept += 1
    inv["prices_updated"] = ck.get("created", "")
    json.dump(inv, open(inv_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
    mk = {}                                   # Card Kingdom NM prices for the market/ list
    for c in inv["cards"]:
        sid = c.get("sf")
        for k in (f"{sid}|{f}|{e}" for f in (0, 1) for e in (0, 1)) if sid else ():
            if k in ck["sf"]: mk[k] = ck["sf"][k]
    out = os.path.join(os.path.dirname(os.path.abspath(inv_path)), "..", "market", "ck.json")
    if os.path.isdir(os.path.dirname(out)):
        json.dump({"created": ck.get("created", ""), "sf": mk}, open(out, "w"), separators=(",", ":"))
    print(f"Re-priced {done} inventory cards, kept {kept} unchanged, CK list {inv['prices_updated']}")
