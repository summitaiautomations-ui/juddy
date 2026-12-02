#!/usr/bin/env python3
"""Turn Friends & Family order texts into a filled-in Discraft stock order form.

Order texts come from the F&F page via Quo and look like:
    [FRIENDS & FAMILY ORDER] Hey Juddy! Here's my list:
    • 2x Discraft Buzzz — Z Line · 173-174g · pink
    • DGA Quake — ProLine · any weight
    ...  — Name
Only Discraft/DGA lines are used; other brands are ignored here (they go to their own supplier).

Usage
  discraft_order.py add [--id QUO_MSG_ID]  < order.txt   # queue the Discraft/DGA discs from one text
  discraft_order.py list                                # what's queued (and anything that needs a decision)
  discraft_order.py build                               # write ~/DiscDiver/orders/Discraft-order-<date>.xlsx
  discraft_order.py done                                # after you've sent it: mark the queue as ordered

Nothing here sends or submits anything. Justin reviews the spreadsheet and emails/uploads it himself.
Private data (names, cells) stays in ~/DiscDiver, never in the git repo.
Needs the form + map from discraft_catalog.py (~/DiscDiver/forms/).
"""
import datetime, json, os, re, shutil, sys

HOME = os.path.expanduser("~")
FORMS = os.path.join(HOME, "DiscDiver", "forms")
ORDERS = os.path.join(HOME, "DiscDiver", "orders")
QUEUE = os.path.join(ORDERS, "discraft-queue.json")
CATALOG = os.path.join(HOME, "juddy", "docs", "brand-catalog.json")
MIN_DISCS = 25
# when a friend says "any weight", pick the first of these that Discraft has in stock
WEIGHT_PREF = ["173-174", "175-176", "170-172", "173+", "175+", "167-169", "177+", "160-166", "151-159", "150", "141-150"]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    json.dump(data, open(tmp, "w"), indent=1)
    os.replace(tmp, path)


def catalog():
    """{(brand, mold, plastic) normalized: form_row} for Discraft + DGA."""
    out = {}
    for b in json.load(open(CATALOG))["brands"]:
        if b["brand"] in ("Discraft", "DGA"):
            for m in b["molds"]:
                for p in m["plastics"]:
                    if isinstance(p, dict) and p.get("form_row"):
                        out[(b["brand"], norm(m["mold"]), norm(p["name"]))] = p["form_row"]
    return out


def parse(text):
    """Pull customer + Discraft/DGA items out of one F&F order text."""
    name = (re.search(r"—\s*([^\n—]+?)\s*$", text.strip()) or [None, ""])[1]
    cell = (re.search(r"^Cell:\s*(.+)$", text, re.M) or [None, ""])[1].strip()
    items = []
    for line in re.findall(r"^\s*•\s*(.+)$", text, re.M):
        q = re.match(r"(\d+)x\s+", line)
        qty = int(q.group(1)) if q else 1
        line = line[q.end():] if q else line
        title, _, sub = line.partition(" — ")
        m = re.match(r"(Discraft|DGA)\s+(.+)$", title.strip(), re.I)
        if not m:
            continue
        brand = "DGA" if m.group(1).upper() == "DGA" else "Discraft"
        parts = [p.strip() for p in sub.split("·")] if sub else []
        plastic = parts[0] if parts else "any plastic"
        weight = next((p for p in parts[1:] if re.search(r"\d|any weight", p, re.I)), "any weight")
        color = ", ".join(p for p in parts[1:] if p not in (weight,))
        items.append({"brand": brand, "mold": m.group(2).strip(), "plastic": plastic,
                      "weight": re.sub(r"(?<=\d)\s*g$", "", weight.strip()), "color": color, "qty": qty})
    return name, cell, items


def cmd_add(args):
    qid = args[args.index("--id") + 1] if "--id" in args else ""
    name, cell, items = parse(sys.stdin.read())
    q = load(QUEUE, {"items": [], "seen": []})
    if qid and qid in q["seen"]:
        print("already queued", qid); return
    for it in items:
        it.update(customer=name, cell=cell, quo_id=qid, added=datetime.date.today().isoformat())
        q["items"].append(it)
    if qid:
        q["seen"].append(qid)
    save(QUEUE, q)
    print(f"queued {sum(i['qty'] for i in items)} Discraft/DGA disc(s) for {name or '?'}")


def resolve(items):
    """Map each queued item to a form cell. Returns (cells {cell: qty}, notes [], problems [])."""
    fmap = {r["row"]: r for r in load(os.path.join(FORMS, "discraft-map.json"), {"rows": []})["rows"]}
    cat = catalog()
    cells, notes, problems = {}, [], []
    for it in items:
        who = f'{it["qty"]}x {it["brand"]} {it["mold"]} — {it["plastic"]} · {it["weight"]} ({it.get("customer") or "?"})'
        row = cat.get((it["brand"], norm(it["mold"]), norm(it["plastic"])))
        if not row:
            problems.append(f"{who}: pick a plastic (not on the form as written)"); continue
        r = fmap.get(row)
        if not r:
            problems.append(f"{who}: row {row} not in the current form — re-run discraft_catalog.py"); continue
        stock = [w for w in r["weights"] if w["s"] == "in"]
        want = re.sub(r"[^\d+-]", "", it["weight"])
        w = next((x for x in stock if x["w"].replace(" ", "") == want), None)
        if not w and want and not re.search(r"any", it["weight"], re.I):
            problems.append(f"{who}: {it['weight']}g is out — in stock: {', '.join(x['w'] for x in stock) or 'none'}"); continue
        if not w:
            w = next((x for p in WEIGHT_PREF for x in stock if x["w"] == p), stock[0] if stock else None)
            if not w:
                problems.append(f"{who}: every weight is out"); continue
            notes.append(f"{who}: any weight → {w['w']}")
        cells[w["cell"]] = cells.get(w["cell"], 0) + it["qty"]
        if it.get("color"):
            notes.append(f"{r['desc']} {w['w']}: color {it['color']} ({it.get('customer') or '?'})")
    return cells, notes, problems


def cmd_list(_):
    q = load(QUEUE, {"items": []})
    if not q["items"]:
        print("nothing queued"); return
    for it in q["items"]:
        print(f'  {it["qty"]}x {it["brand"]} {it["mold"]} — {it["plastic"]} · {it["weight"]}'
              f'{" · " + it["color"] if it.get("color") else ""}  [{it.get("customer") or "?"}]')
    cells, notes, problems = resolve(q["items"])
    total = sum(cells.values())
    print(f"\n{total} disc(s) ready for the form (Discraft minimum is {MIN_DISCS})")
    for p in problems:
        print("  NEEDS A DECISION:", p)


def cmd_build(_):
    import openpyxl
    q = load(QUEUE, {"items": []})
    cells, notes, problems = resolve(q["items"])
    src = os.path.join(FORMS, "discraft-stock.xlsx")
    day = datetime.date.today().isoformat()
    dst = os.path.join(ORDERS, f"Discraft-order-{day}.xlsx")
    os.makedirs(ORDERS, exist_ok=True)
    shutil.copy(src, dst)
    wb = openpyxl.load_workbook(dst)
    ws = wb.worksheets[0]
    for c, n in cells.items():
        ws[c] = n
    wb.save(dst)
    total = sum(cells.values())
    summary = [f"Discraft order {day} — {total} discs (minimum {MIN_DISCS}{', SHORT by ' + str(MIN_DISCS - total) if total < MIN_DISCS else ''})", ""]
    fmap = {r["row"]: r for r in load(os.path.join(FORMS, "discraft-map.json"), {"rows": []})["rows"]}
    by_cell = {w["cell"]: (r["desc"], w["w"]) for r in fmap.values() for w in r["weights"]}
    summary += [f"  {n}x {by_cell[c][0]} {by_cell[c][1]}g   (cell {c})" for c, n in sorted(cells.items(), key=lambda x: int(re.sub(r'\D', '', x[0])))]
    if notes:
        summary += ["", "Notes:"] + ["  " + n for n in notes]
    if problems:
        summary += ["", "NOT on the form yet — needs your call:"] + ["  " + p for p in problems]
    summary += ["", "Fill in your billing/shipping info at the top, then send it to Discraft yourself."]
    open(dst.replace(".xlsx", ".txt"), "w").write("\n".join(summary) + "\n")
    print("\n".join(summary))
    print("\nwrote", dst)


def cmd_done(_):
    q = load(QUEUE, {"items": [], "seen": []})
    hist = load(os.path.join(ORDERS, "discraft-ordered.json"), [])
    hist.append({"ordered": datetime.date.today().isoformat(), "items": q["items"]})
    save(os.path.join(ORDERS, "discraft-ordered.json"), hist)
    q["items"] = []
    save(QUEUE, q)
    print(f"marked {sum(i['qty'] for i in hist[-1]['items'])} disc(s) as ordered; queue cleared")


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds = {"add": cmd_add, "list": cmd_list, "build": cmd_build, "done": cmd_done}
    if not a or a[0] not in cmds:
        sys.exit(__doc__)
    cmds[a[0]](a[1:])
