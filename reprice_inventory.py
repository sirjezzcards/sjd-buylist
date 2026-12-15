"""Re-prices inventory/cards.json from Card Kingdom (ck-prices.json).
Regular cards (incl. foil, borderless, surge etc): CK x 1.15.
Special cards (Secret Lair, Reserved List, Retro Artifacts schematics,
Kaladesh Inventions, Amonkhet Invocations, Expeditions, Special Guests,
serialized): CK x 1.25. Cards with no CK price keep their current price."""
import json, sys

REGULAR, SPECIAL = 1.15, 1.25
SPECIAL_SETS = {"sld", "slp", "slc", "slu", "slx", "mps", "mp2", "exp", "zne", "spg"}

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
        c["p"] = round(price * (SPECIAL if is_special(c) else REGULAR), 2)
        c["sp"] = is_special(c)
        done += 1
    else:
        kept += 1
inv["prices_updated"] = ck.get("created", "")
json.dump(inv, open(inv_path, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(f"Re-priced {done} inventory cards, kept {kept} unchanged, CK list {inv['prices_updated']}")
