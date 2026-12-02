#!/usr/bin/env python3
"""Build the all-brands catalog for the Friends & Family page.

Usage:  python3 brand_catalog.py docs/brand-catalog.json

Source: Infinite Discs' public sitemap (crawling allowed by their robots.txt).
Its URLs are shaped  /<brand>-<mold>/<plastic>, so the sitemap alone gives
every brand -> mold -> plastic. One request per mold page adds the mold's
proper name and photo. No prices or stock are collected.
"""
import json, re, sys, time, urllib.request, urllib.parse, datetime, html as H

BRANDS = {  # display name -> Infinite URL slug
    "ABC Discs": "abc", "Alfa Discs": "alfa-discs", "Birdie Disc Golf Supply": "birdie-disc-golf-supply",
    "Clash Discs": "clash-discs", "Dino Discs": "dino-discs", "Discmania": "discmania", "Disctroyer": "disctroyer",
    "Divergent Discs": "divergent-discs", "Doomsday Discs": "doomsday-discs", "Dynamic Discs": "dynamic-discs",
    "Finish Line Discs": "finish-line-discs", "Infinite Discs": "infinite-discs", "Kastaplast": "kastaplast",
    "Latitude 64": "latitude-64", "Legacy Discs": "legacy", "Lone Star Disc": "lone-star-disc",
    "Meridian Discs": "meridian-discs", "Neptune Discs": "neptune-discs", "Prodiscus": "prodiscus",
    "RPM Discs": "rpm-discs", "Thought Space Athletics": "thought-space-athletics",
    "Trash Panda Disc Golf": "trash-panda-disc-golf", "Uplay Disc Golf": "uplay-disc-golf", "Viking Discs": "viking-discs",
    "Westside Discs": "westside", "Wing It Disc Golf": "wing-it-disc-golf", "Yikun Discs": "yikun",
}
SITE = "https://infinitediscs.com"
SKIP_PLASTIC = re.compile(r"misprint|factory-second|blank|mini|dyed-by", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DiscDiver catalog builder)"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return ""
    finally:
        time.sleep(0.35)


TYPES = {"distance driver": "Distance", "fairway driver": "Fairway", "mid range": "Midrange", "midrange": "Midrange",
         "putt": "Putter", "approach": "Putter"}


def flight_info(page):
    """Return (flight '5/4/0/3' or '', type 'Distance'|'Fairway'|'Midrange'|'Putter'|'') from a mold page."""
    t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", page)))
    f = re.search(r"Manufacturer Flight Numbers\s*(-?[\d.]+\s*/\s*-?[\d.]+\s*/\s*-?[\d.]+\s*/\s*-?[\d.]+)", t)
    u = re.search(r"Primary Use:\s*([A-Za-z &/]+?)\s+(?:Stability|Recommended|Plastic)", t)
    typ = ""
    if u:
        low = u.group(1).lower()
        typ = next((v for k, v in TYPES.items() if k in low), "")
    return (f.group(1).replace(" ", "") if f else ""), typ


def nice(slug):
    w = slug.replace("-", " ").split()
    return " ".join(x.upper() if x in ("x", "z", "s", "g", "k1", "k3", "xl") or re.match(r"^[a-z]{1,3}\d", x) or len(x) <= 2 and x.isalpha() and x not in ("of",) else x.capitalize() for x in w)


def mold_name(page, brand):
    """Mold name from an Infinite mold page title. Titles vary: 'Drop', 'Dynamic Discs Heist - Distance Driver',
    'Kastaplast Alva Disc Golf Driver', 'Latitude 64 Latitude 64 Fire Disc Golf Disc - Pictures...'."""
    t = re.search(r"<title>(.*?)</title>", page, re.S)
    if not t:
        return ""
    full = re.sub(r"\s+", " ", H.unescape(t.group(1))).strip()
    full = re.split(r" Disc Golf (?:Disc|Driver|Putter|Midrange|Mid-Range)\b| - | \| ", full)[0].strip()
    prefs = sorted({brand, brand.replace(" Disc Golf", ""), brand.replace(" Discs", ""), brand.replace(" Disc", ""),
                    brand.split()[0]}, key=len, reverse=True)
    changed = True
    while changed:  # strip the brand, even when it's repeated
        changed = False
        for pref in prefs:
            if full.lower().startswith(pref.lower() + " "):
                full, changed = full[len(pref) + 1:].strip(), True
                break
    return full


def fit_slug(title_name, mslug):
    """Keep only the title words that spell the URL's mold (drops 'Overstable Distance Driver by X' etc.);
    if the title doesn't start with the mold, fall back to the URL name."""
    k = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    toks = title_name.split()
    for want in (mslug, re.sub(r"^the-", "", mslug)):
        for n in range(1, len(toks) + 1):
            if k(" ".join(toks[:n])) == k(want):
                return " ".join(toks[:n]).strip(" ,.;:-")
    t = re.sub(r"^Discs\s+", "", re.split(r"\s+by\s+", title_name)[0]).strip(" ,.;:-")
    if t and (k(mslug).endswith(k(t)) or k(mslug).startswith(k(t))):  # title dropped part of the name ("Wolf" for lone-wolf)
        return nice(mslug)
    if t and len(t.split()) <= 3:  # short title that just spells the mold differently ("Wild Honey", "Fu Shang")
        return t
    return nice(mslug)


def main(dst):
    sm = get(f"{SITE}/Inf_Sitemaps/sitemap1.xml")
    paths = [u.split(".com/", 1)[1] for u in re.findall(r"<loc>([^<]+)</loc>", sm) if ".com/" in u]
    pairs = [p.split("/") for p in paths if p.count("/") == 1 and not p.startswith(("product/", "player", "additional"))]
    out = {"generated": datetime.date.today().isoformat(), "source": "infinitediscs.com", "brands": []}
    total = 0
    for name, slug in BRANDS.items():
        molds = {}
        for mold_slug, plastic in pairs:
            if mold_slug.startswith(slug + "-") and not SKIP_PLASTIC.search(plastic):
                molds.setdefault(mold_slug, set()).add(plastic)
        items = []
        for ms, plastics in sorted(molds.items()):
            page = get(f"{SITE}/{urllib.parse.quote(ms)}")
            img = re.search(r'(?:https://infinitediscs\.com/)?(Inf_Uploads/DiscProducts/W240_[^"\'\s)]+\.(?:webp|jpe?g|png))', page, re.I)
            fl = flight_info(page)
            if not (img or fl[0]):  # not a disc page (bag, apparel...) or didn't load
                continue
            mold = fit_slug(mold_name(page, name), ms[len(slug) + 1:])
            items.append({"mold": mold.strip(), "img": f"{SITE}/{img.group(1)}" if img else "",
                          "plastics": sorted({nice(p) for p in plastics}), "slug": ms,
                          **dict(zip(("flight", "type"), fl))})
        out["brands"].append({"brand": name, "molds": items})
        total += len(items)
        print(f"{name}: {len(items)} molds", flush=True)
    json.dump(out, open(dst, "w"), separators=(",", ":"), ensure_ascii=False)
    print(f"done: {total} molds -> {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
