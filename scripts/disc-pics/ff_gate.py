#!/usr/bin/env python3
"""Put a passcode screen on the Friends & Family page (idempotent).

  python3 ff_gate.py docs/friends-and-family.html [OUT.html]

Only a SHA-256 of the passcode goes in the page (the repo is public). Friends type it once per
device; it's remembered in localStorage. GitHub Pages has no server, so this keeps casual
visitors out but isn't real security. To change the passcode: printf newcode | shasum -a 256,
put the hash in HASH below, and re-run with --force.
"""
import re, sys

HASH = "b69a6579fdd792e7d472f1701191a44c8e8f85b7506304b0cd94a9bc1724084d"
MARK = "<!-- ffgate:v1 -->"

HEAD = """%s
<script>
  window.FF_HASH="%s";
  (function(){var ok=false;try{ok=localStorage.getItem("dd_ff_ok")===window.FF_HASH;}catch(e){}
    if(!ok)document.documentElement.classList.add("locked");})();
</script>
<style>
  #ffGate{display:none;}
  html.locked body>*:not(#ffGate){display:none!important;}
  html.locked #ffGate{display:grid;min-height:100vh;place-items:center;padding:24px 16px;box-sizing:border-box;}
  #ffGate form{width:100%%;max-width:340px;text-align:center;}
  #ffGate img{width:84px;height:84px;border-radius:50%%;object-fit:cover;border:2px solid rgba(223,243,241,.2);}
  #ffGate h1{font-size:24px;margin:14px 0 4px;}
  #ffGate p{color:var(--muted);margin:0 0 18px;font-size:15px;}
  #ffGate input{width:100%%;box-sizing:border-box;padding:13px 15px;border-radius:12px;border:1px solid var(--line);background:var(--panel);
    color:var(--ink);font:16px var(--sans);text-align:center;}
  #ffGate input:focus{outline:2px solid var(--aqua);outline-offset:1px;}
  #ffGate button{margin-top:10px;width:100%%;padding:13px;border:0;border-radius:12px;background:var(--aqua);color:#04231b;font-weight:800;font-size:16px;cursor:pointer;}
  #ffGate .err{color:#ff8a8a;min-height:20px;margin:10px 0 0;font-size:14px;}
  #ffGate .home{display:inline-block;margin-top:14px;color:var(--aqua);font-size:14px;}
</style>
""" % (MARK, HASH)

GATE = """
<div id="ffGate">
  <form id="ffGateForm" autocomplete="off">
    <img src="logo.jpg" alt="">
    <h1>Friends &amp; Family</h1>
    <p>Enter the passcode Juddy sent you.</p>
    <input id="ffCode" type="password" placeholder="Passcode" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="Passcode">
    <button type="submit">Let me in</button>
    <div class="err" id="ffErr"></div>
    <a class="home" href="./">← Back to Disc Diver</a>
  </form>
</div>
<script>
  document.getElementById("ffGateForm").addEventListener("submit",async function(e){
    e.preventDefault();
    var v=document.getElementById("ffCode").value.trim().toLowerCase().replace(/\\s+/g,"");
    var buf=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(v));
    var h=Array.from(new Uint8Array(buf)).map(function(b){return b.toString(16).padStart(2,"0");}).join("");
    if(h===window.FF_HASH){try{localStorage.setItem("dd_ff_ok",h);}catch(e){}
      document.documentElement.classList.remove("locked");window.scrollTo(0,0);}
    else{document.getElementById("ffErr").textContent="That's not it. Text Juddy for the passcode.";}
  });
  if(document.documentElement.classList.contains("locked"))document.getElementById("ffCode").focus();
</script>
"""


def patch(s):
    if MARK in s:
        s = re.sub(re.escape(MARK) + r".*?</style>\n", "", s, count=1, flags=re.S)
        s = re.sub(r'\n<div id="ffGate">.*?</script>\n', "\n", s, count=1, flags=re.S)
    s = s.replace("</head>", HEAD + "</head>", 1)
    s = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + GATE, s, count=1)
    return s


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = sys.argv[1]
    s = open(src).read()
    if MARK in s and "--force" not in sys.argv:
        print("already gated (use --force to re-apply)"); sys.exit()
    out = next((a for a in sys.argv[2:] if not a.startswith("--")), src)
    open(out, "w").write(patch(s))
    print("gated", out)
