#!/usr/bin/env python3
"""Add Huk Lab to the Friends & Family brand catalog.

Huk Lab doesn't make its own molds: it puts its stamps/dyes on other brands' discs.
So each Huk Lab "disc" here is a base mold (e.g. Latitude 64 Pure) and each
"plastic" is one Huk Lab edition of it (e.g. "Opto · Bar Stamp") with its own photo.
Innova and Discraft editions are left out (not available through Justin's suppliers).

Usage:  python3 huklab_catalog.py docs/brand-catalog.json docs/mvp-catalog.json
Re-run after brand_catalog.py / brand_photos.py, since those rebuild the file.
"""
import json, re, sys, urllib.request

FEED = "https://huklab.com/products.json?limit=250&page={}"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SKIP_VENDORS = re.compile(r"^(Innova|Discraft)\b", re.I)
PREFIX = re.compile(r"^(Latitude 64|Dynamic Discs|Westside Discs|Discmania|Kastaplast|MVP Disc Sports|MVP|"
                    r"Streamline Discs|Infinite Discs|Trash Panda( Huk Lab)?)\s+", re.I)
CAT_BRAND = {"Latitude 64": "Latitude 64", "Dynamic Discs": "Dynamic Discs", "Westside Discs": "Westside Discs",
             "Discmania": "Discmania", "Kastaplast": "Kastaplast", "Infinite": "Infinite Discs",
             "Trash Panda": "Trash Panda Disc Golf"}
NOT_FRONT = re.compile(r"bottom|underside|back\b", re.I)


def feed():
    out, page = [], 1
    while page < 10:
        req = urllib.request.Request(FEED.format(page), headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=25) as r:
            ps = json.load(r)["products"]
        if not ps:
            break
        out += ps
        page += 1
    return out


def known_molds(cat, mvp):
    by = {b["brand"]: {m["mold"]: m for m in b["molds"]} for b in cat["brands"]}
    mv = {}
    for L in mvp["lines"]:
        for m in L["molds"]:
            mv[re.sub(r"\s*\((Soft|Firm)\)", "", m["mold"]).strip()] = m
    for v in ("MVP", "Streamline", "Axiom"):
        by[v] = mv
    return by


def main(cat_path, mvp_path):
    cat, mvp = json.load(open(cat_path)), json.load(open(mvp_path))
    known = known_molds(cat, mvp)
    molds, skipped = {}, []
    for p in feed():
        t = p["title"]
        if "disc" not in p.get("product_type", "").lower() or SKIP_VENDORS.match(t) or SKIP_VENDORS.match(p.get("vendor", "")):
            continue
        base = known.get(CAT_BRAND.get(p["vendor"], p["vendor"]), {})
        stamp = (re.search(r"\(([^)]*)\)", t) or [None, ""])[1]
        body = PREFIX.sub("", re.sub(r"\([^)]*\)", "", t)).strip()
        if not stamp:  # e.g. "Neutron Glitch Huk Lab TriFly DyeMax"
            mm = re.search(r"\bHuk Lab\s+(TriFly|DyeMax).*$", body)
            stamp, body = (mm.group(0), body[:mm.start()].strip()) if mm else ("", body)
        if re.search(r"\bDyeMax$", body):  # "Fuzion Felon DyeMax (Huk Lab TriFly)"
            body, stamp = body[:-6].strip(), (stamp + " DyeMax").strip()
        body = re.sub(r"\bHuk Lab\b|\b(Signature|Team) Series\b|\b(Kristin (Tattar|Latt)|Gannon Buhr)\b|\bCollaboration\b|\b\d+x World Champion\b|\b20\d\d\b", "", body)
        body = re.sub(r"\s+", " ", body).strip()
        hits = [n for n in base if re.search(rf"(^|\s){re.escape(n)}$", body, re.I)]
        if hits:
            name = max(hits, key=len)
        else:  # mold not in our catalog yet (new release): take the last word(s), no flight numbers
            mm = re.search(r"(\S+( X| \d)?)$", body)
            name = mm.group(1) if mm else ""
            if not name:
                skipped.append(t); continue
        plastic = body[: len(body) - len(name)].strip()
        stamp = re.sub(r"\bHuk Lab\b\s*|\b(Kristin (Tattar|Latt)|Gannon Buhr)\s*|\s*Collaboration\b", "", stamp).strip() or "TriFly"
        label = " · ".join(x for x in (plastic, stamp) if x)
        imgs = [i["src"].split("?")[0] + "?width=500" for i in p.get("images", []) if not NOT_FRONT.search(i["src"])]
        if not imgs:
            skipped.append(t); continue
        src = base.get(name) or next((v for k, v in base.items() if k.lower() == name.lower()), {})
        m = molds.setdefault(name.lower(), {"mold": name, "img": imgs[0], "plastics": [], "flight": src.get("flight", ""),
                                            "type": src.get("type", ""), "alt": [], "img_src": "official", "noFront": False,
                                            "base": p["vendor"]})
        if label not in [x["name"] for x in m["plastics"]]:
            m["plastics"].append({"name": label, "img": imgs[0]})
    brand = {"brand": "Huk Lab", "molds": sorted(molds.values(), key=lambda m: m["mold"])}
    cat["brands"] = [b for b in cat["brands"] if b["brand"] != "Huk Lab"] + [brand]
    cat["brands"].sort(key=lambda b: b["brand"].lower())
    json.dump(cat, open(cat_path, "w"), separators=(",", ":"), ensure_ascii=False)
    print(f"Huk Lab: {len(molds)} molds, {sum(len(m['plastics']) for m in molds.values())} editions")
    for s in skipped:
        print("  skipped (no matching mold):", s)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
