#!/usr/bin/env python3
"""Add Discraft + DGA to the Friends & Family brand catalog, straight from Discraft's dealer stock form.

  python3 discraft_catalog.py docs/brand-catalog.json

What it does
  1. Downloads Discraft's public stock order form (team.discraft.com/order -> stock.xlsx).
     Every row there is one plastic+mold with a column per weight range; "out"/"N/A" = can't order.
  2. Matches each row to a mold (names + flight numbers from Infinite's mold pages) and to
     Discraft's own front photo (discraft.com product listings).
  3. Writes "Discraft" and "DGA" into brand-catalog.json, each plastic with live in/out weights.
  4. Saves the form + a row/column map to ~/DiscDiver/forms/ so orders can be typed into it later
     (fill_discraft_order.py). Only rows that can be ordered are shown on the site.
Re-run whenever Discraft posts a new form (it says "updated: <date>" at the top).
"""
import html as H, io, json, os, re, sys, urllib.request
from brand_catalog import get, flight_info, SITE as INF

FORM_URL = "https://www.discgolf.discraft.com/forms/stock.xlsx"
FORMS = os.path.expanduser("~/DiscDiver/forms")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CATS = ("distance-driver", "driver", "mid-range", "putt-approach")
NA = re.compile(r"^\s*(out|n/?a)\s*$", re.I)
SKIP_ROW = re.compile(r"white .*bottom|blank top|misprint|mini\b|3 pack|set\b|^order qty|^msrp|climo", re.I)
SKIP_LINE = re.compile(r"^(tour|trophy|victory|major|order qty)$", re.I)  # tour-series specials and Ken Climo's own lines
# words that are plastic / player / edition, not part of the mold name (for molds Infinite doesn't list yet)
PREFIX = re.compile(r"^(new|dga|paul|mcbeth|paige|pierce|pp|ricky|wysocki|rw|anthony|barela|ab|chris|dickerson|cd|"
                    r"big|z|lite|line|esp|flx|fly|dye|mega|glo|swirl|ct|titanium|ti|jawbreaker|hard|soft|putter|x|"
                    r"recycled|atmos|proline|d-line|stone|spark|signature|first|run|elite|-)\s+", re.I)


def fetch(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
    return b if binary else b.decode("utf-8", "replace")


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def read_form(xlsx_bytes):
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(xlsx_bytes)).worksheets[0]
    updated = next((str(c.value) for r in ws.iter_rows(max_row=5) for c in r if c.value and "updated" in str(c.value).lower()), "")
    rows, cols = [], None
    for r in ws.iter_rows(min_row=20, max_row=ws.max_row):
        cell = {c.column_letter: c.value for c in r if c.value not in (None, "")}
        if cell.get("B") == "Line" and cell.get("E") == "Model":
            cols = {k: str(v).strip() for k, v in cell.items() if k in "LMNOPQRS" and re.match(r"^\d", str(v))}
            continue
        if not cols or not cell.get("B") or not cell.get("E") or str(cell.get("B")).lower() == "out":
            if not cell:
                cols = cols  # blank spacer rows keep the current header
            continue
        desc = re.sub(r"^\s*NEW\s*-\s*", "", str(cell.get("T") or "")).strip()
        desc = re.sub(r"\bRecycle Golf\b", "Recycled", re.sub(r"\bSpak\b", "Spark", desc))
        if SKIP_LINE.match(str(cell["B"]).strip()) or (str(cell["B"]).strip().lower() == "signature" and not desc.upper().startswith("DGA")):
            continue
        model = re.sub(r"^\s*NEW\s*-\s*", "", str(cell["E"])).strip()
        if SKIP_ROW.search(desc + " " + model):
            continue
        weights = [{"w": lab, "s": "out" if NA.match(str(cell.get(col, ""))) else "in", "cell": f"{col}{r[0].row}"}
                   for col, lab in cols.items() if not (NA.match(str(cell.get(col, ""))) and str(cell.get(col)).upper().startswith("N"))]
        if not any(w["s"] == "in" for w in weights):
            continue
        rows.append({"row": r[0].row, "line": str(cell["B"]).strip(), "model": model, "desc": desc or f'{cell["B"]} {model}',
                     "weights": weights})
    return updated, rows


def inf_molds(prefix):
    """{mold name: (flight, type, infinite img)} for every Infinite mold page of a brand."""
    sm = get(f"{INF}/Inf_Sitemaps/sitemap1.xml")
    slugs = sorted({u.split(".com/", 1)[1].split("/")[0] for u in re.findall(r"<loc>([^<]+)</loc>", sm)
                    if re.search(rf"\.com/{prefix}-[^/]+/", u, re.I)})
    out = {}
    for s in slugs:
        page = get(f"{INF}/{s}")
        t = re.search(r"<title>\s*(.*?)(?: Disc Golf Disc| - |\s*</title>)", page, re.S)
        if not t:
            continue
        name = re.sub(rf"^{prefix}\s+", "", H.unescape(t.group(1)).strip(), flags=re.I)
        img = re.search(r'(Inf_Uploads/DiscProducts/W240_[^"\'\s)]+\.(?:webp|jpe?g|png))', page, re.I)
        out[name] = (*flight_info(page), f"{INF}/{img.group(1)}" if img else "")
    return out


def discraft_photos():
    """{normalized product title: image url} from discraft.com listings (front shots)."""
    out = {}
    for c in CATS:
        h = fetch(f"https://www.discraft.com/disc-golf/{c}/?count=400")
        for src, title in re.findall(r'data-src="(/product/image/medium/[^"]+)"\s+title="([^"]+)"', h):
            out.setdefault(norm(H.unescape(title)), "https://www.discraft.com" + src)
    return out


def guess_mold(model):
    m = re.sub(r"\s*-?\s*first flight$", "", model, flags=re.I).strip()
    prev = None
    while prev != m:
        prev, m = m, PREFIX.sub("", m).strip()
    return m


def best_photo(photos, mold, desc):
    """Discraft photo whose title ends with the mold and shares the most words with this plastic."""
    want = set(norm(desc).split())
    c = [(len(want & set(t.split())), -len(t), u) for t, u in photos.items() if re.search(rf"(^| ){re.escape(norm(mold))}$", t)]
    return max(c)[2] if c else ""


def mold_of(text, names):
    t = norm(text)
    hits = [n for n in names if re.search(rf"(^| ){re.escape(norm(n))}$", t)]
    return max(hits, key=len) if hits else None


def main(cat_path):
    xlsx = fetch(FORM_URL, binary=True)
    updated, rows = read_form(xlsx)
    os.makedirs(FORMS, exist_ok=True)
    open(os.path.join(FORMS, "discraft-stock.xlsx"), "wb").write(xlsx)
    json.dump({"updated": updated, "rows": rows}, open(os.path.join(FORMS, "discraft-map.json"), "w"), indent=1)
    print(f"form {updated}: {len(rows)} orderable rows")

    photos = discraft_photos()
    print(f"discraft.com photos: {len(photos)}")
    brands = {"Discraft": inf_molds("discraft"), "DGA": inf_molds("dga")}
    print({k: len(v) for k, v in brands.items()})

    built, missing = {"Discraft": {}, "DGA": {}}, []
    for r in rows:
        b = "DGA" if r["desc"].upper().startswith("DGA") else "Discraft"
        desc = re.sub(r"^DGA\s+", "", r["desc"], flags=re.I).strip()
        name = mold_of(desc, brands[b]) or mold_of(r["model"], brands[b])
        if not name:  # newer mold Infinite's sitemap doesn't have: try its mold page directly
            g = guess_mold(r["model"])
            page = get(f"{INF}/{'discraft' if b == 'Discraft' else 'dga'}-{norm(g).replace(' ', '-')}") if g else ""
            if not g:
                missing.append(r["desc"]); continue
            img = re.search(r'(Inf_Uploads/DiscProducts/W240_[^"\'\s)]+\.(?:webp|jpe?g|png))', page, re.I)
            brands[b][g] = (*flight_info(page), f"{INF}/{img.group(1)}" if img else "")
            name = g
        flight, typ, inf_img = brands[b][name]
        plastic = re.sub(r"\s+", " ", re.sub(rf"\b{re.escape(name)}\b", "", desc, flags=re.I)).strip(" -") or r["line"]
        img = photos.get(norm(desc)) or best_photo(photos, name, desc)
        m = built[b].setdefault(name, {"mold": name, "img": "", "plastics": [], "flight": flight, "type": typ,
                                        "alt": [], "img_src": "", "noFront": False})
        if img and not m["img"]:
            m["img"], m["img_src"] = img, "official"
        p = {"name": plastic, "img": img, "weights": [{"w": w["w"], "s": w["s"]} for w in r["weights"]],
             "form_row": r["row"]}
        if plastic not in [x["name"] for x in m["plastics"]]:
            m["plastics"].append(p)
        m["_inf"] = inf_img
    cat = json.load(open(cat_path))
    for b, molds in built.items():
        for m in molds.values():
            if not m["img"]:
                m["img"], m["img_src"] = m["_inf"], "retailer" if m["_inf"] else ""
            m.pop("_inf", None)
        cat["brands"] = [x for x in cat["brands"] if x["brand"] != b] + [{"brand": b, "molds": sorted(molds.values(), key=lambda m: m["mold"])}]
        print(f"{b}: {len(molds)} molds, {sum(len(m['plastics']) for m in molds.values())} plastics, "
              f"{sum(1 for m in molds.values() if m['img_src'] == 'official')} with Discraft photos")
    cat["brands"].sort(key=lambda b: b["brand"].lower())
    json.dump(cat, open(cat_path, "w"), separators=(",", ":"), ensure_ascii=False)
    for d in missing:
        print("  no mold match:", d)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
