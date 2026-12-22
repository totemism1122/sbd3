"""레벨업 폰트를 앱에 쓸 글자만 남겨 site/fonts/ 에 만듭니다.
실행: python3 tools/mkfonts.py <원본 woff2 폴더>   (필요: pip install fonttools brotli)
원본: 눈누 '레벨업'(Hada Type Foundry, SIL OFL 1.1)의 LevelUp-Regular.woff2 · LevelUp-Bold.woff2
남기는 글자: KS X 1001 한글 2,350자 + 영문·숫자·기호 + 앱 원본에 나오는 글자"""
import pathlib, sys
from fontTools import subset

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "fonts"

def chars():
    hangul = {bytes([a, b]).decode("euc-kr") for a in range(0xB0, 0xC9) for b in range(0xA1, 0xFF)}
    marks = set("·‘’“”…–—−×÷±≤≥≈→←↑↓‹›«»•°㎏①②③④⑤✓△▲▼○●")
    return hangul | {chr(c) for c in range(0x20, 0x7F)} | marks | set((ROOT / "prescription.html").read_text(encoding="utf-8"))

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for w in ("Regular", "Bold"):
        opt = subset.Options(flavor="woff2", layout_features=["*"], name_IDs=["*"], notdef_outline=True, hinting=False)
        font = subset.load_font(str(pathlib.Path(sys.argv[1]) / f"LevelUp-{w}.woff2"), opt)
        s = subset.Subsetter(opt); s.populate(unicodes=[ord(c) for c in chars() if c >= " "]); s.subset(font)
        out = OUT / f"LevelUp-{w}.woff2"
        subset.save_font(font, str(out), opt)
        print(out.relative_to(ROOT), out.stat().st_size // 1024, "KB")
