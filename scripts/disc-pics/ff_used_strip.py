#!/usr/bin/env python3
"""F&F page: make the "Or grab one used" strip follow what the visitor is browsing (idempotent).

  python3 ff_used_strip.py docs/friends-and-family.html [OUT.html]

Same mold first, then same brand, then same disc type (glow plastics first in glow mode);
newest pulls fill the rest. The heading changes to match ("Or grab a used Buzzz").
"""
import sys

MARK = "/*usedstrip:v2*/"
OLD_PICK = """  const pick=[...USED].sort(()=>Math.random()-.5).slice(0,10);
  $("urow").innerHTML=pick.map(d=>'<a class="ucard" href="./?q=%23'+d.id+'#shop"><img loading="lazy" src="'+esc(d.photo_url)+'" alt=""><div>'+esc([d.brand,d.mold].filter(x=>x&&x!=="unknown").join(" "))+'<b>$'+esc(d.price_usd)+'</b></div></a>').join("");
  $("ustrip").hidden=!pick.length;}"""
FN = MARK + r"""
let UT=null,UKEY="";
const bn=x=>norm(short(x||""));
function usedType(d){if(!UT){UT={};BR.forEach(b=>b.molds.forEach(m=>{const k=norm(m.mold);if(!(k in UT))UT[k]=m.t;}));}return UT[norm(d.mold)]||"";}
function updateUsed(){if(!USED.length)return;
 const gear=S.brand==="__gear", sb=S.brand&&!gear?bn(S.brand):"", M=S.mold&&!gear?moldOf():null, t=M?M.t:S.t, mk=M?norm(M.mold):"";
 const glowU=d=>/glow|moonshine|eclipse|\bglo\b|luna/i.test((d.plastic||"")+" "+(d.notes||""));
 const sc=d=>(mk&&norm(d.mold)===mk?100:0)+(sb&&bn(d.brand)===sb?20:0)+(t&&usedType(d)===t?10:0)+(S.glow&&glowU(d)?30:0);
 const pick=[...USED].sort((a,b)=>sc(b)-sc(a)||(+b.id||0)-(+a.id||0)).slice(0,10), top=pick[0], s=top?sc(top):0;
 const head=mk&&s>=100?"Or grab a used "+M.mold:sb&&s>=20?"Used "+short(S.brand)+" in stock":t&&s>=10?"Used "+(TLAB[t]||"discs").toLowerCase():S.glow&&s>=30?"Used glow discs":"Or grab one used";
 const key=head+pick.map(d=>d.id).join(",");if(key===UKEY)return;UKEY=key;
 $("uh").textContent="🥏 "+head;
 $("urow").innerHTML=pick.map(d=>'<a class="ucard" href="./?q=%23'+d.id+'#shop"><img loading="lazy" src="'+esc(d.photo_url)+'" alt=""><div>'+esc([d.brand,d.mold].filter(x=>x&&x!=="unknown").join(" "))+'<b>$'+esc(d.price_usd)+'</b></div></a>').join("");
 $("urow").scrollLeft=0;$("ustrip").hidden=!pick.length;}
"""

def patch(s):
    if MARK in s:
        return s, False
    assert OLD_PICK in s, "pick block not found"
    s = s.replace(OLD_PICK, "  }", 1)
    s = s.replace("<h2>🥏 Or grab one used</h2>", '<h2 id="uh">🥏 Or grab one used</h2>', 1)
    s = s.replace("function render(scroll){crumbs();", FN + "function render(scroll){crumbs();updateUsed();", 1)
    assert s.count("updateUsed();") == 1
    return s, True

if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    s, ch = patch(open(sys.argv[1]).read())
    open(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1], "w").write(s)
    print("patched" if ch else "already patched")
