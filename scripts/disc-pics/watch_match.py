#!/usr/bin/env python3
"""Disc Diver watch list: match customer "alert me when found" requests to used discs in stock.

Requests come in as [WATCH LIST] / [LOST DISC] texts to the Quo number (from wishlist.html).
They are stored privately in ~/DiscDiver/watchlist.json -- never in the git repo (it's public).

Usage:
  watch_match.py add            < request.json   # add one request (dedupes on quo_id)
  watch_match.py match                            # print new matches as JSON
  watch_match.py mark REQ_ID DISC_ID [DISC_ID..]  # record that the customer was texted about these discs
  watch_match.py close REQ_ID                     # stop watching (customer bought it / not interested)
  watch_match.py list                             # show open requests

request.json: {"quo_id","received","tag":"WATCH LIST"|"LOST DISC","name","cell","email",
               "discs":[{"brand","plastic","mold","color","weight","budget"}], "notes"}
"""
import csv, json, os, re, sys, datetime

HOME = os.path.expanduser("~")
STORE = os.path.join(HOME, "DiscDiver", "watchlist.json")
SHEET = os.path.join(HOME, "juddy", "disc-pics-data", "sheet.csv")
SITE = "https://discdiver.com/?q=%23{id}#shop"


def norm(s):
    s = re.sub(r"\(.*?\)", "", str(s or "").lower())
    return re.sub(r"[^a-z0-9]", "", s)


def load():
    if not os.path.exists(STORE):
        return {"requests": []}
    return json.load(open(STORE))


def save(db):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + ".tmp"
    json.dump(db, open(tmp, "w"), indent=1)
    os.replace(tmp, STORE)


def stock():
    with open(SHEET, newline="") as f:
        return [d for d in csv.DictReader(f) if (d.get("status") or "").strip().lower() == "available"]


def money(s):
    try:
        return float(re.sub(r"[^\d.]", "", str(s)))
    except ValueError:
        return None


def disc_matches(want, d):
    """Mold must match; brand must match when both are known; price must fit the budget."""
    wm, dm = norm(want.get("mold")), norm(d.get("mold"))
    if len(wm) < 3 or not dm:
        return False
    if wm != dm and not (len(wm) >= 4 and (wm in dm or dm in wm)):
        return False
    wb, db = norm(want.get("brand")), norm(d.get("brand"))
    if wb and db and db != "unknown" and wb not in db and db not in wb:
        return False
    budget, price = money(want.get("budget")), money(d.get("price_usd"))
    if budget and price and price > budget:
        return False
    return True


def closeness(want, d):
    """Extra details that also line up (plastic, color) -- shown to Justin, not required."""
    hits = []
    for k in ("plastic", "color"):
        w = norm(want.get(k))
        if w and w in norm(d.get(k) or "") + norm(d.get("notes") or ""):
            hits.append(k)
    return hits


def cmd_add():
    req = json.load(sys.stdin)
    db = load()
    if req.get("quo_id") and any(r.get("quo_id") == req["quo_id"] for r in db["requests"]):
        print("already have", req["quo_id"]); return
    req["id"] = "W%03d" % (len(db["requests"]) + 1)
    req.setdefault("received", datetime.datetime.now().isoformat(timespec="minutes"))
    req.update(status="open", alerted=[])
    db["requests"].append(req)
    save(db)
    print("added", req["id"], req.get("name"), [x.get("mold") for x in req.get("discs", [])])


def cmd_match():
    db, inv = load(), stock()
    out = []
    for r in db["requests"]:
        if r.get("status") != "open":
            continue
        for want in r.get("discs", []):
            found = [d for d in inv if d["id"] not in r["alerted"] and disc_matches(want, d)]
            if found:
                out.append({"request": r["id"], "tag": r.get("tag"), "name": r.get("name"), "cell": r.get("cell"),
                            "email": r.get("email"), "wanted": want,
                            "matches": [{"id": d["id"], "brand": d["brand"], "mold": d["mold"], "plastic": d["plastic"],
                                         "color": d["color"], "weight": d.get("scale_weight_g") or d.get("stamped_weight_g"),
                                         "price": d["price_usd"], "also_matches": closeness(want, d),
                                         "link": SITE.format(id=d["id"])} for d in found]})
    print(json.dumps(out, indent=1))


def cmd_mark(rid, ids):
    db = load()
    r = next(x for x in db["requests"] if x["id"] == rid)
    r["alerted"] = sorted(set(r["alerted"]) | set(ids))
    r["last_alert"] = datetime.datetime.now().isoformat(timespec="minutes")
    save(db); print("marked", rid, r["alerted"])


def cmd_close(rid):
    db = load()
    next(x for x in db["requests"] if x["id"] == rid)["status"] = "closed"
    save(db); print("closed", rid)


def cmd_list():
    for r in load()["requests"]:
        if r.get("status") == "open":
            print(r["id"], r.get("tag"), r.get("name"), r.get("cell"), "|",
                  "; ".join(" ".join(filter(None, [d.get("brand"), d.get("plastic"), d.get("mold"), d.get("color")])) for d in r["discs"]),
                  "| alerted:", r["alerted"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    {"add": lambda: cmd_add(), "match": lambda: cmd_match(), "list": lambda: cmd_list(),
     "mark": lambda: cmd_mark(a[1], a[2:]), "close": lambda: cmd_close(a[1])}[a[0]]()
