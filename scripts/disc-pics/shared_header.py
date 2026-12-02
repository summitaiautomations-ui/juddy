#!/usr/bin/env python3
"""Give every discdiver.com sub-page the same slim header as the home page (idempotent).

  python3 shared_header.py docs/            # patches stories.html, wishlist.html, friends-and-family.html
  python3 shared_header.py docs/ OUTDIR/    # write patched copies to OUTDIR instead

Replaces each page's old <nav class="nav"> bar. On Friends & Family the header scrolls away
(its sticky "‹ Back" bar stays pinned); everywhere else the header sticks to the top.
"""
import os, re, sys

MARK = "<!-- header:v2 -->"
PAGES = {  # file -> which link is highlighted
    "stories.html": "stories", "wishlist.html": "request", "friends-and-family.html": "ff",
}

CSS = """
  /* ---------- shared header v2 (same as home) ---------- */
  .hdr{position:sticky;top:0;z-index:30;background:rgba(6,24,31,.92);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);}
  .hdr.static{position:relative;}
  .hdr-in{max-width:1200px;margin:0 auto;display:flex;align-items:center;gap:12px;padding:8px 16px;}
  .hdr .mark{display:flex;align-items:center;gap:10px;text-decoration:none;font-weight:800;font-size:18px;letter-spacing:-.01em;white-space:nowrap;color:var(--ink);}
  .hdr .mark img{width:36px;height:36px;border-radius:50%;object-fit:cover;border:2px solid rgba(223,243,241,.2);}
  .hdr .topnav{display:flex;margin:0 0 0 auto;gap:16px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;font-size:14px;font-weight:700;}
  .hdr .topnav::-webkit-scrollbar{display:none;}
  .hdr .topnav a{white-space:nowrap;color:var(--aqua);text-decoration:none;opacity:.85;}
  .hdr .topnav a:hover{text-decoration:underline;opacity:1;}
  .hdr .topnav a.on{opacity:1;text-decoration:underline;text-underline-offset:5px;text-decoration-thickness:2px;}
  .hdr .srch{flex:none;width:38px;height:38px;border-radius:50%;border:1px solid var(--line);background:var(--panel);color:var(--ink);
    display:grid;place-items:center;text-decoration:none;}
  .hdr .srch svg{width:18px;height:18px;}
  @media (max-width:640px){.hdr-in{flex-wrap:wrap;row-gap:6px;padding:8px 12px;}.hdr .topnav{order:3;width:100%;margin:0;justify-content:flex-start;font-size:13.5px;}
    .hdr .srch{margin-left:auto;}}
"""

SEARCH_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round">'
              '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>')


def header(on):
    links = [("ff", "friends-and-family.html", "👋 Friends &amp; Family"), ("shop", "./#shop", "🥏 Shop"),
             ("stories", "stories.html", "💬 Stories"), ("request", "wishlist.html", "🔎 Request")]
    # F&F link only shows on its own page; elsewhere the existing snippet adds it for people who've used it
    nav = "".join(f'<a href="{h}"{" class=\"on\"" if k == on else ""}>{t}</a>' for k, h, t in links if k != "ff" or on == "ff")
    return (f'<header class="hdr{" static" if on == "ff" else ""}">{MARK}\n  <div class="hdr-in">\n'
            f'    <a class="mark" href="./"><img src="logo.jpg" alt="">Disc Diver</a>\n'
            f'    <nav class="topnav">{nav}</nav>\n'
            f'    <a class="srch" href="./#shop" aria-label="Search used discs">{SEARCH_SVG}</a>\n  </div>\n</header>')


def patch(s, on):
    if MARK in s:
        return s, False
    old = re.search(r'<nav class="nav"><div class="nav-in">.*?</div></nav>', s, re.S)
    if not old:
        raise SystemExit("old nav not found")
    s = s.replace(old.group(0), header(on), 1)
    s = s.replace("</style>", CSS + "</style>", 1)
    return s, True


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src
    for f, on in PAGES.items():
        out, changed = patch(open(os.path.join(src, f)).read(), on)
        open(os.path.join(dst, f), "w").write(out)
        print(f, "patched" if changed else "already has header v2")
