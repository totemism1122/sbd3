"""prescription.html(아티팩트 원본) → site/index.html(정적 호스팅 + PWA) 변환."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
src = (ROOT / "prescription.html").read_text(encoding="utf-8").replace("site/fonts/", "./fonts/")
i = src.index("</style>") + len("</style>")
head_part, body_part = src[:i], src[i:]

HEAD_EXTRA = '''<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="description" content="피로도에 맞춰 스쿼트·벤치·데드리프트의 오늘 중량과 세트를 계산하는 자기조절 트레이닝 앱">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#EDF1F7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0F1D36" media="(prefers-color-scheme: dark)">
<link rel="preload" href="./fonts/LevelUp-Regular.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="./fonts/LevelUp-Bold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="manifest" href="./manifest.webmanifest">
<link rel="icon" type="image/png" href="./icons/favicon.png">
<link rel="apple-touch-icon" href="./icons/apple-touch-icon.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="3대 처방">
'''

CSS_EXTRA = '''<style>
html{-webkit-text-size-adjust:100%}
img{max-width:100%}
body{padding-bottom:env(safe-area-inset-bottom)}
.masthead .wrap{padding-top:calc(18px + env(safe-area-inset-top))}
.utilbar{display:flex; gap:6px; align-items:center}
.themebtn{
  appearance:none; cursor:pointer; border:1px solid var(--line-2); background:var(--surface);
  color:var(--ink-2); border-radius:7px; padding:6px 10px; font-size:12px; font-weight:600;
  font-family:var(--f-body); white-space:nowrap;
}
.themebtn:hover{border-color:var(--ink-3)}
.themebtn:focus-visible{outline:2px solid var(--accent); outline-offset:2px}
.themebtn.cta{background:var(--accent); border-color:var(--accent); color:var(--accent-on)}
</style>
'''

TAIL = '''
<script>
(function(){
  /* ---- 테마: 시스템 / 라이트 / 다크 순환 ---- */
  var KEY = "rx3-theme";
  var modes = [
    {v:"system", t:"테마 · 시스템"},
    {v:"light",  t:"테마 · 라이트"},
    {v:"dark",   t:"테마 · 다크"}
  ];
  function get(){ try{ return localStorage.getItem(KEY) || "system"; }catch(e){ return "system"; } }
  function apply(v){
    if(v === "system") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", v);
  }
  var bar = document.createElement("div");
  bar.className = "utilbar";
  var tb = document.createElement("button");
  tb.className = "themebtn";
  tb.type = "button";
  bar.appendChild(tb);
  function paint(){
    var v = get();
    apply(v);
    tb.textContent = (modes.filter(function(m){ return m.v === v; })[0] || modes[0]).t;
  }
  tb.addEventListener("click", function(){
    var v = get();
    var i = modes.map(function(m){ return m.v; }).indexOf(v);
    var next = modes[(i + 1) % modes.length].v;
    try{ localStorage.setItem(KEY, next); }catch(e){}
    paint();
  });
  paint();

  /* ---- 홈 화면 설치 ---- */
  var deferred = null;
  var ib = document.createElement("button");
  ib.className = "themebtn cta"; ib.type = "button"; ib.textContent = "앱으로 설치"; ib.hidden = true;
  bar.appendChild(ib);
  window.addEventListener("beforeinstallprompt", function(e){
    e.preventDefault(); deferred = e; ib.hidden = false;
  });
  ib.addEventListener("click", function(){
    if(!deferred) return;
    deferred.prompt();
    deferred.userChoice.finally(function(){ deferred = null; ib.hidden = true; });
  });
  window.addEventListener("appinstalled", function(){ ib.hidden = true; });

  var host = document.querySelector(".masthead .wrap");
  if(host) host.appendChild(bar);

  /* ---- 서비스 워커 ---- */
  if("serviceWorker" in navigator && location.protocol !== "file:"){
    window.addEventListener("load", function(){
      navigator.serviceWorker.register("./sw.js").catch(function(){});
    });
  }
})();
</script>
</body>
</html>
'''

out = ("<!doctype html>\n<html lang=\"ko\">\n<head>\n" + HEAD_EXTRA + head_part + "\n" + CSS_EXTRA +
       "</head>\n<body>\n" + body_part.strip() + "\n" + TAIL)
(ROOT / "site" / "index.html").write_text(out, encoding="utf-8")
print("index.html", len(out), "chars")
