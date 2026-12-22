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
</style>
'''

TAIL = '''
<script>
(function(){
  /* ---- 화면 밝기 · 앱 설치: 설정 목록의 #hostRows 자리에 두 줄로 붙습니다 ---- */
  var KEY = "rx3-theme", MODES = {system:"휴대폰 설정", light:"밝게", dark:"어둡게"}, NEXT = {system:"light", light:"dark", dark:"system"};
  var host = null, deferred = null;
  function get(){ try{ var v = localStorage.getItem(KEY); return MODES[v] ? v : "system"; }catch(e){ return "system"; } }
  function apply(){
    if(get() === "system") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", get());
  }
  function row(id, name, val){
    return '<div class="row"><button type="button" class="hit" id="' + id + '" aria-label="' + name + ' ' + val + '"></button><span class="nm">' + name + '</span><span class="val" style="font-size:16px;grid-column:2/4">' + val + '</span></div>';
  }
  function draw(){
    if(!host || !host.isConnected) return;
    host.innerHTML = row("themeRow", "화면 밝기", MODES[get()]) + (deferred ? row("installRow", "앱으로 설치", "") : "");
  }
  window.rx3HostRows = function(node){ host = node; draw(); };
  document.addEventListener("click", function(e){
    var b = e.target.closest && e.target.closest("#themeRow,#installRow");
    if(!b) return;
    if(b.id === "themeRow"){ try{ localStorage.setItem(KEY, NEXT[get()]); }catch(x){} apply(); draw(); return; }
    if(!deferred) return;
    deferred.prompt();
    deferred.userChoice.finally(function(){ deferred = null; draw(); });
  });
  window.addEventListener("beforeinstallprompt", function(e){ e.preventDefault(); deferred = e; draw(); });
  window.addEventListener("appinstalled", function(){ deferred = null; draw(); });
  apply();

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
