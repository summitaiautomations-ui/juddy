#!/usr/bin/env python3
"""Shop-first home page layout for discdiver.com (idempotent patch of docs/index.html).

  python3 home_layout.py docs/index.html [out.html]

Adds: slim sticky header, quick-shop buttons in the hero, swipeable rows (new arrivals / glow / under $10),
shop-by-type tiles, an "Under $10" filter; moves the dive video + social buttons below the shop.
Safe to re-run: it does nothing if the page already has the new layout.
"""
import re, sys

MARK = "<!-- layout:v2 -->"

CSS = """
  /* ---------- layout v2: header, quick buttons, rails ---------- */
  .hdr{position:sticky;top:0;z-index:30;background:rgba(6,24,31,.92);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);}
  .hdr-in{max-width:1200px;margin:0 auto;display:flex;align-items:center;gap:12px;padding:8px 16px;}
  .hdr .mark{display:flex;align-items:center;gap:10px;text-decoration:none;font-weight:800;font-size:18px;letter-spacing:-.01em;white-space:nowrap;}
  .hdr .mark img{width:36px;height:36px;border-radius:50%;object-fit:cover;border:2px solid rgba(223,243,241,.2);}
  .hdr .topnav{margin:0 0 0 auto;gap:16px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;}
  .hdr .topnav::-webkit-scrollbar{display:none;}
  .hdr .topnav a{white-space:nowrap;}
  .hdr .srch{flex:none;width:38px;height:38px;border-radius:50%;border:1px solid var(--line);background:var(--panel);color:var(--ink);
    display:grid;place-items:center;cursor:pointer;}
  .hdr .srch svg{width:18px;height:18px;}
  @media (max-width:640px){.hdr-in{flex-wrap:wrap;row-gap:6px;padding:8px 12px;}.hdr .topnav{order:3;width:100%;margin:0;justify-content:flex-start;font-size:13.5px;}
    .hdr .srch{margin-left:auto;}}
  .hero .brandlogo{width:112px!important;height:112px!important;margin-bottom:6px!important;}
  .hero h1{font-size:clamp(40px,9vw,84px);}
  .quick{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;width:100%;max-width:520px;margin-top:6px;}
  .quick button{padding:13px 10px;border-radius:12px;border:1px solid rgba(200,242,238,.28);background:rgba(255,255,255,.06);color:var(--ink);
    font:inherit;font-weight:800;font-size:15px;letter-spacing:.02em;cursor:pointer;transition:background .15s,transform .15s;}
  .quick button:hover{background:rgba(58,214,214,.16);transform:translateY(-1px);}
  .quick button small{display:block;font-weight:600;font-size:12px;color:var(--muted);letter-spacing:0;}
  @media (min-width:760px){.quick{grid-template-columns:repeat(4,minmax(0,1fr));max-width:720px;}}
  .rails{max-width:1200px;margin:0 auto;padding:8px 0 4px;}
  .rail{margin:18px 0 6px;}
  .railhead{display:flex;align-items:baseline;justify-content:space-between;gap:12px;padding:0 16px;margin-bottom:10px;}
  .railhead h2{margin:0;font-size:clamp(19px,2.6vw,24px);letter-spacing:-.01em;}
  .railhead button{background:none;border:0;color:var(--aqua);font:inherit;font-weight:700;font-size:14px;cursor:pointer;white-space:nowrap;}
  .track{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding:2px 16px 10px;scrollbar-width:thin;}
  .mini{flex:0 0 150px;scroll-snap-align:start;background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;
    text-align:left;color:var(--ink);font:inherit;padding:0;cursor:pointer;transition:transform .15s,border-color .15s;}
  .mini:hover{transform:translateY(-2px);border-color:var(--aqua-deep);}
  .mini .ph{aspect-ratio:1;background:#0a1c23;display:block;width:100%;object-fit:cover;}
  .mini .mb{padding:8px 10px 10px;display:block;}
  .mini .mt{display:block;font-weight:750;font-size:13.5px;line-height:1.25;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
  .mini .ms{display:block;font-size:12px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
  .mini .mp{display:flex;justify-content:space-between;align-items:baseline;margin-top:4px;font-weight:800;color:var(--aqua);}
  .mini .mp i{font-style:normal;font-weight:600;font-size:11.5px;color:var(--faint);}
  @media (min-width:760px){.mini{flex-basis:180px;}}
  .types{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:0 16px;}
  .types button{padding:16px 12px;border-radius:14px;border:1px solid var(--line);background:linear-gradient(160deg,var(--panel2),var(--panel));
    color:var(--ink);font:inherit;font-weight:800;font-size:16px;text-align:left;cursor:pointer;}
  .types button small{display:block;color:var(--muted);font-weight:600;font-size:12.5px;}
  .types button:hover{border-color:var(--aqua-deep);}
  @media (min-width:760px){.types{grid-template-columns:repeat(4,minmax(0,1fr));}}
  .shopbar{top:54px;}
  .hero .impact{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;padding:10px 8px!important;width:100%;max-width:520px;}
  .hero .impact[hidden]{display:none!important;}
  .hero .impact .istat{padding:0!important;margin:0!important;border:0!important;background:none!important;}
  .hero .impact .iico{display:none!important;}
  .hero .impact .inum{font-size:24px!important;line-height:1.1!important;}
  .hero .impact .ilab{font-size:10.5px!important;letter-spacing:.06em!important;line-height:1.25!important;}
"""

HEADER = """<header class="hdr">""" + MARK + """
  <div class="hdr-in">
    <a class="mark" href="./"><img src="logo.jpg" alt="">Disc Diver</a>
    <nav class="topnav"><a href="#shop">🥏 Shop</a><a href="stories.html">💬 Stories</a><a href="wishlist.html">🔎 Request</a></nav>
    <button class="srch" type="button" id="srchBtn" aria-label="Search discs"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg></button>
  </div>
</header>
"""

QUICK = """    <div class="quick">
      <button type="button" data-quick="new">✨ New arrivals<small>fresh from the water</small></button>
      <button type="button" data-quick="glow">🌙 Glow<small>light it up</small></button>
      <button type="button" data-quick="cheap">💸 Under $10<small>bag fillers</small></button>
      <button type="button" data-quick="factory">🏭 Factory new<small>never thrown</small></button>
    </div>
"""

RAILS = """<section class="rails" id="rails" aria-label="Featured discs"></section>
"""

JS = r"""
<script>/* layout v2: quick buttons, rails, type tiles */
(function(){
const $=id=>document.getElementById(id);
const cheap=d=>(parseFloat(d.price_usd)||99)<=10;
const avail=()=>NORM.filter(d=>d.status==="available"&&d.photo_url);
function go(show,type){SHOW=show||"all";TYPE=type||"all";$("showSel").value=SHOW;$("typeSel").value=TYPE;$("q").value="";
 draw("");drawChart();$("shop").scrollIntoView({behavior:"smooth"});}
function mini(d){const f=parseFlight(d);
 return '<button type="button" class="mini" data-pick="'+d.id+'"><img class="ph" loading="lazy" src="'+d.photo_url+'" alt="">'+
  '<span class="mb"><span class="mt">'+titleOf(d).replace(/^unknown\s+/i,"")+'</span><span class="ms">'+(d.plastic&&d.plastic!=="unknown"?cap(d.plastic):"&nbsp;")+'</span>'+
  '<span class="mp">$'+(d.price_usd||"?")+(f?'<i>'+f.join(" | ")+'</i>':'')+'</span></span></button>';}
function rail(title,list,show){if(!list.length)return "";
 return '<div class="rail"><div class="railhead"><h2>'+title+'</h2><button type="button" data-viewall="'+show+'">View all '+list.length+' →</button></div>'+
  '<div class="track">'+list.slice(0,14).map(mini).join("")+'</div></div>';}
window.renderRails=function(){const el=$("rails");if(!el||typeof NORM==="undefined"||!NORM.length)return;const a=avail();
 const byNew=a.filter(d=>NEW_ARRIVAL.has(d.id)).sort((x,y)=>(+y.id||0)-(+x.id||0));
 const glow=a.filter(isGlow), low=a.filter(cheap).sort((x,y)=>(parseFloat(x.price_usd)||0)-(parseFloat(y.price_usd)||0));
 const counts={};a.forEach(d=>{const c=catOf(d);counts[c]=(counts[c]||0)+1;});
 const T=[["Distance Drivers","🚀"],["Fairway Drivers","🎯"],["Midranges","🛶"],["Putters & Approach","🕳️"]];
 el.innerHTML=rail("Just pulled from the water",byNew,"new")+rail("🌙 Glow discs",glow,"glow")+rail("💸 Under $10",low,"cheap")+
  '<div class="rail"><div class="railhead"><h2>Shop by type</h2></div><div class="types">'+
  T.map(([t,e])=>'<button type="button" data-type="'+t+'">'+e+' '+t+'<small>'+(counts[t]||0)+' in stock</small></button>').join("")+'</div></div>';};
document.addEventListener("click",e=>{let b;
 if(b=e.target.closest("[data-quick]"))return go(b.dataset.quick);
 if(b=e.target.closest("[data-viewall]"))return go(b.dataset.viewall);
 if(b=e.target.closest("[data-type]"))return go("all",b.dataset.type);
 if(b=e.target.closest("[data-pick]")){SHOW="all";TYPE="all";$("showSel").value="all";$("typeSel").value="all";
  $("q").value="#"+b.dataset.pick;draw($("q").value);drawChart();$("shop").scrollIntoView({behavior:"smooth"});return;}
 if(e.target.closest("#srchBtn")){$("shop").scrollIntoView({behavior:"smooth"});setTimeout(()=>$("q").focus({preventScroll:true}),350);}});
})();
</script>
"""


def patch(s):
    if MARK in s:
        return s, False
    def rep(a, b, count=1):
        nonlocal s
        if a not in s:
            raise SystemExit("anchor not found: " + a[:70])
        s = s.replace(a, b, count)
    rep("</style>", CSS + "</style>")
    # header right after the shipping strip
    s = re.sub(r'(<p class="shipping-top">.*?</p>\n)', lambda m: m.group(1) + HEADER, s, count=1, flags=re.S)
    if MARK not in s:
        raise SystemExit("anchor not found: shipping-top")
    # hero: drop the big social buttons + old nav (header has the nav; socials stay in the bottom CTA), add quick buttons
    hero = re.search(r'<section class="hero">.*?</section>', s, re.S).group(0)
    new_hero = re.sub(r'\s*<div class="socials">.*?</div>\n', "\n", hero, count=1, flags=re.S)
    new_hero = re.sub(r'\s*<nav class="topnav">.*?</nav>\n', "\n" + QUICK, new_hero, count=1, flags=re.S)
    new_hero = new_hero.replace("Grab one below.", "Cleaned up and ready to fly.").replace(
        " &mdash; cleaned up and ready to fly. Cleaned up and ready to fly.", " &mdash; cleaned up and ready to fly.")
    s = s.replace(hero, new_hero)
    # dive video moves below the shop (after the reunited stories)
    vid = re.search(r'<section class="vidsec">.*?</section>\n', s, re.S).group(0)
    s = s.replace(vid, RAILS, 1)
    rep('<section class="cta">', vid + '\n<section class="cta">')
    # Under $10 filter
    rep('<option value="glow">🌙 Glow discs only</option>', '<option value="glow">🌙 Glow discs only</option>\n      <option value="cheap">💸 Under $10</option>')
    rep('SHOW==="glow"?isGlow(d):isFactory(d)', 'SHOW==="glow"?isGlow(d):SHOW==="cheap"?(parseFloat(d.price_usd)||99)<=10:isFactory(d)')
    rep("drawChart();factoryBar();", "drawChart();factoryBar();if(window.renderRails)renderRails();")
    rep("</body>", JS + "</body>")
    return s, True


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = sys.argv[1]
    out, changed = patch(open(src).read())
    open(sys.argv[2] if len(sys.argv) > 2 else src, "w").write(out)
    print("patched" if changed else "already on layout v2")
