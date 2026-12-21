"""앱 아이콘(바벨) 생성 — site/icons/*.png"""
import pathlib
from PIL import Image, ImageDraw
OUT = pathlib.Path(__file__).resolve().parent.parent / "site" / "icons"
BLUE, WHITE, GOLD = (11, 78, 162), (255, 255, 255), (224, 177, 10)

def draw(size, pad):
    im = Image.new("RGB", (size, size), BLUE)
    d = ImageDraw.Draw(im)
    s = size / 512
    cx, cy, inner = size / 2, size / 2, (512 - 2 * pad) * s / 512
    def R(x0, y0, x1, y1, c, r=0):
        d.rounded_rectangle([cx + x0 * inner, cy + y0 * inner, cx + x1 * inner, cy + y1 * inner], radius=r * inner, fill=c)
    R(-200, -12, 200, 12, WHITE, 6)                     # 봉
    for sgn in (-1, 1):
        R(sgn * 150 - 22 if sgn > 0 else -150 - 22 + 0, -110, sgn * 150 + 22 if sgn > 0 else -150 + 22, 110, WHITE, 10)
        R(sgn * 110 - 16, -78, sgn * 110 + 16, 78, GOLD, 8)
    return im

OUT.mkdir(parents=True, exist_ok=True)
draw(512, 40).save(OUT / "icon-512.png")
draw(192, 40).save(OUT / "icon-192.png")
draw(180, 40).save(OUT / "apple-touch-icon.png")
draw(64, 20).save(OUT / "favicon.png")
draw(512, 110).save(OUT / "icon-maskable-512.png")
print("icons ok")
