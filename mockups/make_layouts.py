"""화면 배치 시안 4종(레벨업 폰트 + 네이비) — SVG와 PNG를 함께 만든다.
실행: python3 mockups/make_layouts.py   (폰트를 CDN에서 읽으므로 인터넷 필요)"""
import pathlib
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent
CDN = "https://cdn.jsdelivr.net/gh/Project-Noonnu/2610132210@levelup-regular/levelup-regular/LevelUp-%s.woff2"
FONT = "".join("@font-face{font-family:LevelUp;font-weight:%d;src:url('%s') format('woff2')}" % (w, CDN % n)
               for w, n in ((400, "Regular"), (600, "SemiBold"), (700, "Bold")))
NAVY = dict(bg="#0F1D36", s1="#182A4A", s2="#243A60", ink="#EFF3FA", ink2="#AFBDD5", ink3="#8295B5",
            btn="#EFF3FA", on="#0F1D36", good="#6CC79A", warn="#E3B04B", bar="#8295B5")
LIGHT = dict(bg="#EDF1F7", s1="#FFFFFF", s2="#DAE2EE", ink="#14274A", ink2="#45587A", ink3="#566886",
             btn="#14274A", on="#FFFFFF", good="#1F7A50", warn="#A06A00", bar="#8A9AB5")
PL = {20: ("#2F6FD0", 96), 10: ("#2E9A62", 70), 2.5: ("#C8412F", 42)}
W, H = 390, 844

class P:
    def __init__(s, c): s.c, s.o = c, []
    def add(s, x): s.o.append(x)
    def r(s, x, y, w, h, f, rx=0, extra=""): s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{s.c.get(f, f)}" {extra}/>')
    def t(s, x, y, v, z, f="ink", w=400, a="start"): s.add(f'<text x="{x}" y="{y}" font-size="{z}" font-weight="{w}" fill="{s.c.get(f, f)}" text-anchor="{a}">{v}</text>')
    def u(s, x, y, v, unit, z, uz, f="ink", a="start"):   # 큰 숫자 + 작은 단위
        s.t(x, y, f'{v}<tspan dx="{uz*.3}" font-size="{uz}" font-weight="400" fill="{s.c["ink2"]}">{unit}</tspan>', z, f, 700, a)
    def btn(s, y, v, x=24, w=342): s.r(x, y, w, 58, "btn", 14); s.t(x+w/2, y+37, v, 19, "on", 700, "middle")
    def info(s, x, y, m="?"): s.add(f'<circle cx="{x}" cy="{y}" r="11" fill="none" stroke="{s.c["ink3"]}" stroke-width="1.5"/>'); s.t(x, y+5, m, 13, "ink2", 700, "middle")
    def tabs(s, on):
        s.r(0, 772, W, 72, "bg")
        for i, v in enumerate(("오늘", "주간", "기록", "설정")):
            s.t(49+97.5*i, 808, v, 15, "ink" if i == on else "ink3", 700 if i == on else 400, "middle")
        s.r(49+97.5*on-14, 820, 28, 3, "ink", 1.5)
    def prog(s, y, n, d):
        g = 5; w = (342-g*(n-1))/n
        for i in range(n): s.r(24+i*(w+g), y, w, 5, "ink" if i < d else "s2", 2.5)
    def barbell(s, cy, plates, k=1.0):
        s.r(24, cy-4, 342, 8, "bar", 4)
        for side in (-1, 1):
            x = 195+side*86; s.r(x-4, cy-13*k, 8, 26*k, "bar", 2)
            x += side*7
            for p in plates:
                f, h = PL[p]; w = {20: 22, 10: 17, 2.5: 10}[p]*min(k, 1.15); h *= k
                s.r(x if side > 0 else x-w, cy-h/2, w, h, f, 4); x += side*(w+3)
    def chips(s, y, vals, on, x=24, w=342, h=52):
        n = len(vals); g = 7; cw = (w-g*(n-1))/n
        for i, v in enumerate(vals):
            s.r(x+i*(cw+g), y, cw, h, "btn" if i == on else "s2", 11)
            s.t(x+i*(cw+g)+cw/2, y+h/2+6.5, v, 18, "on" if i == on else "ink", 700 if i == on else 400, "middle")
    def line(s, y, x=24, w=342): s.r(x, y, w, 1, "s2")
    def path(s, d, c="ink", w=3): s.add(f'<path d="{d}" fill="none" stroke="{s.c.get(c, c)}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')

def a1(p):
    p.path("M34 38 L26 46 L34 54", "ink2", 2.5); p.prog(82, 5, 3)
    p.t(24, 158, "근육 · 관절", 38, w=700); p.t(24, 204, "컨디션", 38, w=700)
    for i, v in enumerate(("매우 좋음", "좋음", "보통", "나쁨", "매우 나쁨")):
        y = 262+i*78; on = i == 1
        p.r(24, y, 342, 66, "btn" if on else "s1", 14); p.t(46, y+41, v, 20, "on" if on else "ink", 700 if on else 400)
    p.tabs(0)
def a2(p):
    p.prog(42, 9, 4); p.t(24, 104, "벤치프레스", 24, w=700); p.t(366, 104, "탑세트", 17, "ink2", a="end")
    p.u(195, 312, "85", "kg", 176, 24, a="middle")
    p.barbell(420, (20, 10, 2.5), 1.15); p.t(195, 506, "한쪽 20 + 10 + 2.5", 16, "ink2", a="middle")
    p.t(195, 588, "3회", 40, w=700, a="middle"); p.t(187, 622, "2회 여유 남기기", 17, "ink2", a="middle"); p.info(270, 616)
    p.btn(676, "세트 완료"); p.tabs(0)
def a3(p):
    p.t(24, 72, "3대 합", 24, w=700); p.info(108, 64)
    p.u(24, 210, "233.4", "kg", 98, 20)
    for i, (n, v, w) in enumerate((("스쿼트", "134.2", 134), ("벤치프레스", "99.2", 99), ("데드리프트", "–", 0))):
        y = 306+i*104; p.t(24, y, n, 18); p.t(366, y, v, 28, w=700, a="end"); p.r(24, y+18, 342, 12, "s1", 6)
        if w: p.r(24, y+18, 342*w/170, 12, "ink2", 6)
    for i in range(5): p.add(f'<circle cx="{155+i*20}" cy="700" r="{5 if i == 0 else 4}" fill="{p.c["ink"] if i == 0 else p.c["s2"]}"/>')
    p.t(195, 742, "옆으로 넘기면 달력", 15, "ink3", a="middle"); p.tabs(2)

def b1(p):
    p.t(24, 72, "오늘 컨디션", 24, w=700)
    for i, (n, v, d) in enumerate((("수면 시간", "6–7시간", 4), ("수면의 질", "좋음", 4), ("근육 · 관절", "보통", 3), ("정신적 여유", "좋음", 4), ("활력", "", 0))):
        y = 134+i*104; p.t(24, y, n, 19, w=600); p.t(366, y, v, 17, "ink2", a="end")
        p.r(38, y+35, 314, 4, "s2", 2)
        for j in range(5):
            on = d == j+1; p.add(f'<circle cx="{38+j*78.5}" cy="{y+37}" r="{15 if on else 7}" fill="{p.c["btn"] if on else p.c["s2"]}"/>')
    p.r(24, 676, 342, 58, "s1", 14); p.t(195, 713, "운동 시작", 19, "ink3", 700, "middle"); p.tabs(0)
def b2(p):
    p.r(0, 0, 104, 772, "s1")
    rows = [("20", 1), ("42.5", 1), ("60", 1), ("72.5", 1), ("85", 0), ("80", 2), ("80", 2), ("80", 2), ("80", 2)]
    for i, (v, st) in enumerate(rows):
        y = 62+i*66
        if st == 0: p.r(10, y-31, 94, 48, "bg", 12); p.r(94, y-31, 10, 48, "bg")
        p.t(48, y, v, 26 if st == 0 else 19, "ink" if st == 0 else "ink3", 700 if st == 0 else 400, "middle")
        if st == 1: p.path(f"M78 {y-7} l4 4 l7 -8", "good", 2.5)
    p.t(52, 722, "데드 145", 16, "ink2", a="middle"); p.line(676, 16, 72)
    p.t(130, 72, "벤치프레스", 24, w=700); p.t(130, 100, "탑세트", 17, "ink2")
    p.u(126, 268, "85", "kg", 132, 22)
    p.t(130, 334, "3회", 34, w=700); p.t(130, 366, "2회 여유 남기기", 17, "ink2")
    x = 130
    p.r(130, 456, 236, 7, "bar", 3)
    for w in (20, 10, 2.5):
        f, h = PL[w]; bw = {20: 30, 10: 24, 2.5: 15}[w]; p.r(x+34, 459.5-h*.62, bw, h*1.24, f, 4); x += bw+4
    p.t(130, 556, "한쪽 20 + 10 + 2.5", 16, "ink2"); p.btn(676, "세트 완료", 130, 236); p.tabs(0)
def b3(p):
    p.r(0, 0, 104, 772, "s1")
    for i, (d, n) in enumerate((("14", "수"), ("12", "월"), ("8", "목"), ("6", "화"))):
        y = 128+i*92
        if i == 0: p.r(10, y-40, 94, 68, "bg", 12); p.r(94, y-40, 10, 68, "bg")
        p.t(52, y, d, 28, "ink" if i == 0 else "ink3", 700 if i == 0 else 400, "middle"); p.t(52, y+20, n, 14, "ink3", a="middle")
    p.t(52, 62, "10월", 18, "ink2", 600, "middle")
    p.t(130, 72, "벤치프레스", 24, w=700); p.u(126, 206, "85", "kg", 120, 22)
    p.t(130, 254, "3회, 2회 여유", 19)
    for i, (k, v) in enumerate((("백오프", "3 · 3 · 3"), ("추정 1RM", "99.2"), ("컨디션", "보통"))):
        y = 332+i*62; p.t(130, y, k, 17, "ink2"); p.t(366, y, v, 20, w=600, a="end"); p.line(y+22, 130, 236)
    p.tabs(2)

def c1(p):
    p.t(195, 92, "오늘 컨디션", 18, "ink2", a="middle"); p.t(195, 236, "11", 150, w=700, a="middle"); p.t(195, 286, "두 문항 남음", 18, "ink2", a="middle")
    p.r(0, 380, W, 420, "s1", 26); p.r(175, 394, 40, 4, "s2", 2)
    p.t(24, 454, "정신적 여유", 28, w=700); p.t(24, 484, "스트레스가 적을수록 높게", 16, "ink2")
    p.chips(520, "12345", 3, h=76); p.t(24, 626, "매우 나쁨", 15, "ink3"); p.t(366, 626, "매우 좋음", 15, "ink3", a="end")
    p.btn(676, "다음"); p.tabs(0)
def c2(p):
    p.t(195, 64, "벤치프레스", 20, w=600, a="middle"); p.path("M34 50 L27 57 L34 64", "ink3", 2.5); p.path("M356 50 L363 57 L356 64", "ink3", 2.5)
    p.barbell(178, (20, 10, 2.5), 1.6); p.t(195, 356, "85 kg", 68, w=700, a="middle")
    p.r(0, 400, W, 400, "s1", 26); p.r(175, 414, 40, 4, "s2", 2)
    p.t(24, 462, "한 횟수", 17, "ink2"); p.chips(476, "12345", 2)
    p.t(24, 570, "남은 여유", 17, "ink2"); p.info(108, 564); p.chips(584, ("0", "1", "2", "3", "4", "5+"), 2)
    p.btn(676, "세트 완료"); p.tabs(0)
def c3(p):
    p.t(24, 68, "10월", 26, w=700); hit = {6, 8, 12, 14}
    for d in range(1, 32):
        c = (d+2) % 7; r = (d+2)//7; x = 45+c*50; y = 122+r*56
        if d == 14: p.add(f'<circle cx="{x}" cy="{y-6}" r="21" fill="{p.c["btn"]}"/>')
        elif d in hit: p.add(f'<circle cx="{x}" cy="{y-6}" r="21" fill="{p.c["s2"]}"/>')
        p.t(x, y, str(d), 17, "on" if d == 14 else "ink" if d in hit else "ink3", 700 if d in hit else 400, "middle")
    p.r(0, 436, W, 360, "s1", 26); p.r(175, 450, 40, 4, "s2", 2)
    p.t(24, 504, "14일 수요일", 17, "ink2"); p.t(24, 564, "벤치프레스", 28, w=700)
    p.t(24, 640, "85 kg", 52, w=700); p.t(366, 640, "3회", 28, w=600, a="end"); p.line(672); p.t(24, 712, "백오프 80 kg", 17, "ink2"); p.t(366, 712, "3 · 3 · 3", 18, a="end"); p.tabs(2)

def chev(p, y): p.path(f"M356 {y-8} l7 7 l-7 7", "ink3", 2.5)
def d1(p):
    p.t(24, 72, "오늘", 34, w=700); p.t(366, 72, "10월 16일 금요일", 16, "ink2", a="end")
    for i, (n, v, u) in enumerate((("컨디션", "양호", ""), ("벤치프레스", "85", "kg"), ("데드리프트", "145", "kg"), ("보조운동", "3", "개"))):
        y = 118+i*132; p.line(y); p.t(24, y+46, n, 19, "ink2"); p.u(24, y+106, v, u, 52, 20, "good" if i == 0 else "ink")
        if i == 0: p.path(f"M345 {y+62} l6 6 l11 -13", "good", 3)
        else: chev(p, y+66)
    p.btn(676, "벤치프레스 시작"); p.tabs(0)
def d2(p):
    p.path("M34 56 L26 64 L34 72", "ink2", 2.5); p.t(195, 72, "벤치프레스", 20, w=600, a="middle")
    rows = [("20", "8", 1), ("42.5", "5", 1), ("60", "3", 1), ("72.5", "2", 1), ("85", "3", 0), ("80", "3", 2), ("80", "3", 2), ("80", "3", 2), ("80", "3", 2)]
    y = 112
    for v, n, st in rows:
        if st == 0:
            p.r(12, y-6, 366, 132, "s1", 18); p.t(30, y+84, v+" kg", 64, w=700); p.t(360, y+82, n+"회", 32, w=700, a="end"); p.t(30, y+112, "2회 여유 남기기", 15, "ink2"); y += 140
        else:
            p.t(30, y+28, v+" kg", 20, "ink3" if st == 1 else "ink2"); p.t(326, y+28, n+"회", 18, "ink3" if st == 1 else "ink2", a="end")
            if st == 1: p.path(f"M343 {y+21} l5 5 l9 -10", "good", 2.5)
            y += 51
    p.btn(690, "세트 완료"); p.tabs(0)
def d3(p):
    p.t(24, 72, "기록", 34, w=700)
    for i, (n, v, c) in enumerate((("3대 합", "233.4 kg", "ink"), ("추정 1RM", "+3 kg", "good"), ("주 2회 달성", "2 / 3주", "ink"), ("이번 주 80% 세트", "8", "ink"), ("컨디션과 수행", "4 / 10회", "ink3"), ("세션", "4건", "ink"))):
        y = 112+i*106; p.line(y); p.t(24, y+62, n, 19, "ink2"); p.t(336, y+64, v, 30, c, 700, "end"); chev(p, y+55)
    p.tabs(2)

BOARDS = [
 ("A", "한 장씩 넘기기", "질문 하나, 세트 하나가 화면 하나입니다.", (a1, a2, a3), ("고르면 바로 다음 문항", "지금 할 세트만", "그림 하나씩 옆으로"), NAVY),
 ("B", "세로 줄과 지금 할 것", "왼쪽 줄에 전체 순서, 오른쪽에 지금 할 하나를 둡니다.", (b1, b2, b3), ("다섯 문항 한눈에", "전체 세트와 현재 세트", "날짜를 고르면 그날 기록"), NAVY),
 ("C", "위는 보기, 아래는 입력", "위에는 바벨이나 달력, 엄지가 닿는 아래에는 입력만 둡니다.", (c1, c2, c3), ("아래에서만 고르기", "바벨을 보며 바로 입력", "날짜를 누르면 아래에 기록"), NAVY),
 ("D", "답만 모은 목록", "한 줄에 답 하나만 두고, 누르면 자세한 화면이 열립니다.", (d1, d2, d3), ("오늘 할 일 목록", "세트 전체를 표로", "그림 대신 판정부터"), NAVY),
 ("A-밝게", "A안의 밝은 화면", "휴대폰이 밝은 모드일 때의 네이비입니다.", (a1, a2, a3), ("고르면 바로 다음 문항", "지금 할 세트만", "그림 하나씩 옆으로"), LIGHT),
]
def board(key, title, sub, fns, caps, c):
    BW, BH, g = 1390, 1060, 60; o = []
    for i, f in enumerate(fns):
        p = P(c); p.r(0, 0, W, H, "bg"); f(p); x = 50+i*(W+g)
        o.append(f'<clipPath id="k{i}"><rect width="{W}" height="{H}" rx="34"/></clipPath><g transform="translate({x},130)"><g clip-path="url(#k{i})">{"".join(p.o)}</g></g>'
                 f'<text x="{x+W/2}" y="1018" font-size="19" fill="#33425E" text-anchor="middle">{caps[i]}</text>')
    head = f'<text x="50" y="62" font-size="34" font-weight="700" fill="#14274A">{key.split("-")[0]+"안. " if "-" not in key else ""}{title}</text><text x="50" y="98" font-size="19" fill="#33425E">{sub}</text>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BW} {BH}" width="{BW}" height="{BH}" font-family="LevelUp, sans-serif"><style>{FONT}</style><rect width="{BW}" height="{BH}" fill="#C9D3E2"/>{head}{"".join(o)}</svg>'

def render(jobs):   # jobs: [(파일 이름, svg)]
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, svg in jobs:
            f = OUT / f"layout-{name}.svg"; f.write_text(svg, encoding="utf-8")
            w, h = (int(v) for v in svg.split('viewBox="0 0 ')[1].split('"')[0].split())
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1.5)
            pg.set_content('<body style="margin:0">'+svg+'</body>')
            pg.evaluate("Promise.all([400,600,700].map(w=>document.fonts.load(w+' 20px LevelUp','가A1')))"); pg.wait_for_timeout(300)
            assert pg.evaluate("[...document.fonts].every(f=>f.status==='loaded')"), "폰트를 읽지 못함"
            pg.screenshot(path=str(f.with_suffix(".png"))); pg.close()
        b.close()

if __name__ == "__main__":
    render([(bd[0], board(*bd)) for bd in BOARDS])
