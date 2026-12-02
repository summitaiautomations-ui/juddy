#!/usr/bin/env python3
"""Turn MVP's wholesale order form (.xls) into the friends-order catalog.

Usage:  python3 mvp_catalog.py ~/Desktop/MVP-Wholesale.xls docs/mvp-catalog.json

Reads the "Order Form" sheet: each plastic block has a header row
(plastic name + weight columns) followed by one row per mold. MVP marks
stock with cell colours, which we turn into a status per weight range:
  no fill / cyan / yellow -> "in"   (cyan = recently restocked)
  light grey              -> "out"
  dark grey               -> not offered (left out)
Prices are deliberately NOT exported -- the page is quote-only.
Needs:  pip install xlrd   (xlrd 2.x reads legacy .xls with formatting)
"""
import json, re, sys, datetime
import xlrd

OUT_GREY, NOT_OFFERED, RESTOCK = (150, 150, 150), (51, 51, 51), (0, 204, 255)
# (name col, first weight col; actual weight columns are read from each header) for the left and right blocks on each row
BLOCKS = [(0, 6), (21, 27)]
TYPE_RE = re.compile(r"\((Driver|Midrange|Putter)\)", re.I)


def main(src, dst):
    bk = xlrd.open_workbook(src, formatting_info=True)
    sh = bk.sheet_by_name("Order Form")

    def colour(r, c):
        xf = bk.xf_list[sh.cell_xf_index(r, c)]
        return bk.colour_map.get(xf.background.pattern_colour_index)

    def text(r, c):
        v = sh.cell_value(r, c) if c < sh.ncols else ""
        return str(v).strip()

    lines = []
    for name_c, w_c in BLOCKS:
        r = 0
        while r < sh.nrows:
            # header row = weight labels like "155-59" to the right of the plastic name
            cols = [c for c in range(w_c, min(w_c + 13, sh.ncols))
                    if re.match(r"(\d{3}-\d{2,3}|Blanks)$", text(r, c))]
            labels = [text(r, c) for c in cols]
            if text(r, name_c) and cols and re.match(r"\d{3}-", labels[0]):
                plastic = text(r, name_c)
                brand = plastic.split()[0].strip('"')
                molds = []
                r += 1
                while r < sh.nrows and text(r, name_c):
                    raw = text(r, name_c)
                    weights = []
                    for c, lab in zip(cols, labels):
                        col = colour(r, c)
                        if col == NOT_OFFERED:
                            continue
                        st = "out" if col == OUT_GREY else "in"
                        weights.append({"w": lab if lab != "Blanks" else "Blank", "s": st,
                                        "new": col == RESTOCK})
                    if weights:
                        m = TYPE_RE.search(raw)
                        mold = TYPE_RE.sub("", raw).replace("New!", "").strip()
                        molds.append({"mold": re.sub(r"\s+", " ", mold),
                                      "type": m.group(1).title() if m else "",
                                      "isNew": "new!" in raw.lower(),
                                      "weights": weights})
                    r += 1
                if molds and not re.search(r"quantity|pallet", plastic, re.I):  # skip case/pallet bulk blocks
                    lines.append({"plastic": plastic.strip('"').replace('"', ""), "brand": brand,
                                  "molds": molds})
                continue
            r += 1

    version = text(0, 3).split(".")[0]
    out = {"version": version, "generated": datetime.date.today().isoformat(), "lines": lines}
    with open(dst, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    nm = sum(len(l["molds"]) for l in lines)
    print(f"{len(lines)} plastic lines, {nm} molds -> {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
