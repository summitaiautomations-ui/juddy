#!/usr/bin/env python3
"""Swap catalog photos to each brand's OWN official product photos (Shopify product feeds),
so the Friends & Family page doesn't lean on a competing retailer's images.

Usage:  python3 brand_photos.py docs/brand-catalog.json ["Brand Name" ...]   # optional: only these brands

For every brand with an official store (Shopify or WooCommerce), each mold gets the first photo of the
best-matching official product ("img_src": "official"). Infinite Discs' own brand keeps its
photos ("img_src": "brand"). Anything else keeps whatever it had and is reported, so it can be
reviewed ("img_src": "retailer").
"""
import html, json, re, sys, time, urllib.request

OFFICIAL = {  # catalog brand name -> official store
    "Discmania": "discmania.net", "Doomsday Discs": "doomsdaydiscs.com", "Dynamic Discs": "dynamicdiscs.com",
    "Kastaplast": "kastaplast.com", "Latitude 64": "latitude64.com", "Meridian Discs": "meridiandiscs.com",
    "Thought Space Athletics": "thoughtspaceathletics.com", "Trash Panda Disc Golf": "trashpandadiscgolf.com",
    "Viking Discs": "vikingdiscs.com", "Westside Discs": "westsidediscs.com",
    # WooCommerce stores (read via the public Store API)
    "Alfa Discs": "alfadiscs.com", "Divergent Discs": "divergentdiscs.com", "Finish Line Discs": "finishlinediscs.com",
    "RPM Discs": "rpmdiscs.com", "Yikun Discs": "yikundiscgolf.com", "Prodiscus": "prodiscus.fi",
}
OWN_BRAND = {"Infinite Discs"}  # infinitediscs.com is this brand's own site
SKIP = re.compile(r"gift card|bundle|starter set|box set|mystery|\bbag|towel|\bhat\b|shirt|\btee\b|hoodie|sweat|sticker|mini|marker|beanie|apparel|"
                  r"\bpin\b|enamel|poster|print\b|patch|bandana|flag|banner|lanyard|\bpack\b|\bset\b", re.I)
DISCY = re.compile(r"disc|driver|putter|putt|mid|approach|fairway|distance", re.I)
NOTICE = re.compile(r"assorted|color[-_ ]?(notice|disclaimer)|colors?[-_]may|random", re.I)
# Hand-checked fixes after eyeballing every photo: "nofront" = brand only shoots the underside;
# an int = use that extra photo of the product instead of the first one.
MANUAL = {("Kastaplast", "Rask"): "nofront", ("Westside Discs", "King"): "nofront",
          ("Westside Discs", "Swan 1 Reborn"): 1, **{("Trash Panda Disc Golf", m): "nofront" for m in
          ("Canyon", "Dune", "Inner Core", "Outer Core", "Ozone", "Procyon", "Tropos")}}


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DiscDiver catalog)"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.load(r)
    except Exception:
        return None


def woo(domain):
    """WooCommerce Store API, reshaped to look like Shopify products."""
    out, page = [], 1
    while page < 20:
        j = get_json(f"https://{domain}/wp-json/wc/store/v1/products?per_page=100&page={page}")
        time.sleep(0.4)
        if not j or not isinstance(j, list):
            break
        out += [{"title": html.unescape(p.get("name", "")), "images": [{"src": i["src"]} for i in p.get("images", [])],
                 "product_type": " ".join(c.get("name", "") for c in p.get("categories", [])),
                 "tags": [t.get("name", "") for t in p.get("tags", [])], "woo": True} for p in j]
        if len(j) < 100:
            break
        page += 1
    return out


def products(domain):
    shop = shopify(domain)
    return shop if shop else woo(domain)


def shopify(domain):
    out, page = [], 1
    while page < 20:
        j = get_json(f"https://{domain}/products.json?limit=250&page={page}")
        time.sleep(0.4)
        if not j or not j.get("products"):
            break
        out += j["products"]
        page += 1
    return out


def words(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def sized(src, w=500):
    if "/wp-content/" in src:  # WooCommerce: no resize parameter
        return src
    return src + ("&" if "?" in src else "?") + f"width={w}"


def best(mold, molds, prods):
    m = words(mold)
    if not m:
        return None
    longer = [words(x) for x in molds if words(x) != m and re.search(rf"\b{re.escape(m)}\b", words(x))]
    cands = []
    for p in prods:
        t = words(p.get("title", ""))
        if not p.get("images") or SKIP.search(p.get("title", "") + " " + p.get("product_type", "")):
            continue
        if not re.search(rf"\b{re.escape(m)}\b", t):
            continue
        if any(re.search(rf"\b{re.escape(L)}\b", t) for L in longer):
            continue
        cands.append((0 if DISCY.search(p.get("product_type", "") + " " + " ".join(p.get("tags", []) if isinstance(p.get("tags"), list) else [str(p.get("tags", ""))])) else 1, len(t.split()), t, p))
    if not cands:
        return None
    cands.sort(key=lambda c: c[:3])
    return cands[0][3]


def main(path, only=()):
    cat = json.load(open(path))
    report = {}
    for b in cat["brands"]:
        name = b["brand"]
        if name in OWN_BRAND:
            for m in b["molds"]:
                m["img_src"] = "brand"
            continue
        if only and name not in only:
            continue
        if name not in OFFICIAL:
            for m in b["molds"]:
                m["img_src"] = "retailer" if m.get("img") else ""
            report[name] = f"no official feed ({len(b['molds'])} molds kept as-is)"
            continue
        prods = products(OFFICIAL[name])
        names = [m["mold"] for m in b["molds"]]
        hit = 0
        for m in b["molds"]:
            fix = MANUAL.get((name, m["mold"]))
            if fix == "nofront":
                m.update(img="", alt=[], img_src="", noFront=True); continue
            p = best(m["mold"], names, prods)
            imgs = [i["src"] for i in (p or {}).get("images", []) if not NOTICE.search(i["src"])]
            if isinstance(fix, int) and len(p["images"]) > fix:
                imgs = [p["images"][fix]["src"]] + [i for i in imgs if i != p["images"][fix]["src"]]
            if p and imgs:
                m["img"] = sized(imgs[0])
                m["alt"] = [sized(i) for i in imgs[1:4]]
                m["img_src"] = "official"
                m["noFront"] = False
                hit += 1
            else:
                m["img_src"] = "retailer" if m.get("img") else ""
        report[name] = f"{hit}/{len(b['molds'])} official ({len(prods)} products)"
        print(name, report[name], flush=True)
    json.dump(cat, open(path, "w"), separators=(",", ":"), ensure_ascii=False)
    for k, v in report.items():
        if "no official" in v:
            print(k, v)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], set(sys.argv[2:]))
