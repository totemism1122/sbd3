"""prescription.html → dist/artifact.html (Claude 앱 안의 아티팩트로 올릴 전체 문서).

아티팩트는 한 장짜리 완전한 HTML이어야 하므로, 원본 앞뒤에 문서 껍데기를 붙입니다.
사이트(Cloudflare)용 파일은 build.py가 만듭니다 — 이 스크립트와는 별개입니다.
"""
import base64, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEAD = ('<!DOCTYPE html><html><head><meta charset=utf8>'
        '<meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<style>:root{color-scheme:light;box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);'
        'padding-bottom:env(safe-area-inset-bottom,0px)}html{scroll-padding-top:env(safe-area-inset-top,0px)}'
        'body{margin:0;padding:0;font:14px -apple-system,BlinkMacSystemFont,sans-serif;background:#fff;color:#000}'
        'img{max-width:100%}[hidden]:not([hidden=until-found i]){display:none!important}</style></head><body>\n')
src = (ROOT / "prescription.html").read_text(encoding="utf-8").rstrip("\n")
# 아티팩트는 한 파일이라 폰트를 문서 안에 넣습니다
src = re.sub(r'url\("(site/fonts/[^"]+)"\)', lambda m: "url(data:font/woff2;base64," + base64.b64encode((ROOT / m.group(1)).read_bytes()).decode() + ")", src)
out = ROOT / "dist" / "artifact.html"
out.parent.mkdir(exist_ok=True)
out.write_text(HEAD + src + "\n\n</body></html>", encoding="utf-8")
print(out.relative_to(ROOT), len(out.read_text(encoding="utf-8")), "chars")
