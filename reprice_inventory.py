"""Re-prices inventory/cards.json from Card Kingdom (ck-prices.json).
Regular cards (incl. foil, borderless, surge etc): CK x 1.15.
Special cards (Secret Lair, Reserved List, Retro Artifacts schematics,
Kaladesh Inventions, Amonkhet Invocations, Expeditions, Special Guests,
serialized): CK x 1.25. Played cards take 10% off per condition step
(SP/LP -10%, MP -20%, HP -30%, Damaged -40%). Prices are rounded to a whole
dollar or 50c: under $10 up to the next 50c; $10+ down, unless within 10c
of the next step up. Minimum $1.00.
Cards with no CK price keep their current price."""
import json, math, sys

REGULAR, SPECIAL = 1.15, 1.25
COND = {"NM": 1.0, "SP/LP": 0.9, "LP": 0.9, "SP": 0.9, "MP": 0.8, "HP": 0.7, "DMG": 0.6, "Damaged": 0.6}
SPECIAL_SETS = {"sld", "slp", "slc", "slu", "slx", "mps", "mp2", "exp", "zne", "spg"}

def nice(v):
    if v < 10:                             # under $10: round up to the next 50c
        return max(1.0, math.ceil(v * 2 - 1e-9) / 2)
    steps = int(v * 2 + 1e-9)              # $10+: whole 50c steps below the price
    if (steps + 1) / 2 - v <= 0.10:        # close to the next step: round up
        steps += 1
    return max(1.0, steps / 2)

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

inv_path, ck_path = sys.argv[1], sys.argv[2]
inv = json.load(open(inv_path, encoding="utf-8"))
ck = json.load(open(ck_path, encoding="utf-8"))
sf = ck["sf"]
done = kept = 0
for c in inv["cards"]:
    sid = c.get("sf")
    price = None
    if sid:
        f = 1 if c.get("f") else 0
        et = 1 if "etched" in c.get("t", "").lower() else 0
        for k in (f"{sid}|{f}|{et}", f"{sid}|{f}|{1 - et}"):
            if k in sf:
                price = sf[k]
                break
    if price:
        c["p"] = nice(price * (SPECIAL if is_special(c) else REGULAR) * COND.get(c.get("c", "NM"), 1.0))
        c["sp"] = is_special(c)
        done += 1
    else:
        kept += 1
inv["prices_updated"] = ck.get("created", "")
json.dump(inv, open(inv_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(f"Re-priced {done} inventory cards, kept {kept} unchanged, CK list {inv['prices_updated']}")
