#!/usr/bin/env python3
"""Add product photos to the Friends & Family catalog.

Usage:  python3 mvp_images.py docs/mvp-catalog.json

Run after mvp_catalog.py. For every mold it opens the brand's disc page
(mvpdiscsports.com / axiomdiscs.com / streamlinediscs.com /discs/<mold>/),
collects the 500x500 product thumbnails, and picks the ones whose filename
matches the plastic (e.g. "Proton-Wave"). Falls back to any photo of the
mold. Writes "img" (main) and "alt" (up to 4 more colors) onto each mold.
Images are linked from the manufacturer's site, not copied.
"""
import json, re, sys, time, urllib.request

SITES = {"MVP": "https://mvpdiscsports.com", "Axiom": "https://axiomdiscs.com",
         "Streamline": "https://streamlinediscs.com"}
STRIP = r"\b(conrad|simon line|mcmahon|hokom|new!)\b"
_cache = {}


def fetch(url):
    if url in _cache:
        return _cache[url]
    html = ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (catalog image lookup)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            if r.status == 200:
                html = r.read().decode("utf-8", "replace")
    except Exception:
        pass
    time.sleep(0.25)  # be polite
    _cache[url] = html
    return html


def slugs(mold):
    m = mold.lower()
    m = re.sub(r"\(.*?\)", "", m)
    full = re.sub(r"[^a-z0-9]+", "-", m).strip("-")
    base = re.sub(r"[^a-z0-9]+", "-", re.sub(STRIP, "", m)).strip("-")
    first = base.split("-")[0]
    out = []
    for s in (full, base, first):
        if s and s not in out:
            out.append(s)
    return out


def thumbs(site, mold):
    for s in slugs(mold):
        html = fetch(f"{site}/discs/{s}/")
        found = sorted(set(re.findall(r"wp-content/uploads/[^\"' )]+?-500x500\.(?:jpg|jpeg|png|webp)", html)))
        if found:
            return [f"{site}/{f}" for f in found]
    return []


def pick(urls, plastic, mold):
    pl = plastic.lower()
    word = pl.split()[-1]                      # neutron / proton / electron ...
    cosmic = "cosmic" in pl
    variant = next((v for v in ("soft", "firm") if v in mold.lower()), None)

    def ok(u):
        f = u.rsplit("/", 1)[-1].lower()
        if word not in f or ("cosmic" in f) != cosmic:
            return False
        if word == "eclipse" and ("total" in f) != ("total" in pl):
            return False
        return True
    hits = [u for u in urls if ok(u)] or urls
    if variant:
        hits = [u for u in hits if variant in u.lower()] or hits
    return hits


def main(path):
    cat = json.load(open(path))
    n = got = 0
    for line in cat["lines"]:
        sites = [SITES[line["brand"]]] if line["brand"] in SITES else list(SITES.values())
        for m in line["molds"]:
            n += 1
            urls = []
            for site in sites:
                urls = thumbs(site, m["mold"])
                if urls:
                    break
            hits = pick(urls, line["plastic"], m["mold"]) if urls else []
            hits = [h for h in hits if "combo" not in h.lower()]  # "Combo" shots are side views, not the front
            if hits:
                got += 1
                m["img"] = hits[0]
                m["alt"] = hits[1:5]
            else:
                m.pop("img", None); m.pop("alt", None)
    json.dump(cat, open(path, "w"), separators=(",", ":"))
    print(f"photos for {got}/{n} molds")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
