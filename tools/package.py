"""배포용 압축 파일 만들기: build.py로 site/index.html을 새로 만든 뒤
dist/rx3-site-<버전>.zip 에 site 폴더와 배포 안내를 담습니다. 버전은 site/sw.js의 VERSION을 따릅니다."""
import pathlib, re, subprocess, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
subprocess.run([sys.executable, str(ROOT / "build.py")], check=True)
ver = re.search(r'const VERSION = "([^"]+)"', (ROOT / "site" / "sw.js").read_text(encoding="utf-8")).group(1)
name = f"rx3-site-{ver}"
out = ROOT / "dist" / f"{name}.zip"
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted((ROOT / "site").rglob("*")):
        if f.is_file() and f.name != ".DS_Store":
            z.write(f, f"{name}/site/{f.relative_to(ROOT / 'site').as_posix()}")
    z.write(ROOT / "docs" / "배포-Cloudflare.md", f"{name}/배포-Cloudflare.md")
print(out.relative_to(ROOT))
