"""고른 조합 견본 — 오늘 A(한 장씩) · 주간/설정 D(목록) · 기록 C(위 보기, 아래 고르기). 숫자는 예시.
실행: python3 mockups/make_layout_mix.py"""
from make_layouts import P, NAVY, LIGHT, FONT, PL, W, H, render, chev
PL.update({15: ("#D9A92B", 84), 1.25: ("#A9B4C6", 32)})

# 달력 등급 색 (바탕, 글자): 양호 · 보통 · 주의 · 경고
NAVY["tier"] = dict(g=("#1D4A48", "#8FE0B8"), n=("#27477F", "#B5CFFA"), a=("#55461F", "#F0C76C"), r=("#5C2C3A", "#F5A3B2"))
LIGHT["tier"] = dict(g=("#CDE8DB", "#14603C"), n=("#CFDDF5", "#1C4A8F"), a=("#F3E3BC", "#7A5200"), r=("#F5D3D9", "#9E1B34"))
DAYS = {1: "r", 6: "n", 8: "a", 12: "g", 14: "g"}
def title(p, v, right=""):
    p.t(24, 70, v, 22, w=700)
    if right: p.t(366, 70, right, 14, "ink2", a="end")
def bar(p, y, ratio, f="ink2", x=24, w=342, h=5): p.r(x, y, w, h, "s2", h/2); ratio and p.r(x, y, w*min(1, ratio), h, f, h/2)
def bang(p, x, y): p.add(f'<circle cx="{x}" cy="{y}" r="10" fill="{p.c["warn"]}"/>'); p.t(x, y+5, "!", 13, "bg", 700, "middle")
def check(p, x, y): p.path(f"M{x} {y} l5 5 l9 -11", "good", 2.5)
def back(p, v): p.path("M32 56 L25 64 L32 72", "ink2", 2.5); p.t(195, 70, v, 17, w=600, a="middle")
def dim(p, x, y, v, on=False, w=58):   # 모드 고르기 칸
    p.r(x, y, w, 36, "btn" if on else "s2", 9); p.t(x+w/2, y+23.5, v, 14, "on" if on else "ink2", 700 if on else 400, "middle")

# ---------- 오늘 (A) ----------
def t_q(p):
    p.path("M32 40 L25 47 L32 54", "ink2", 2.5); p.prog(78, 5, 3)
    p.t(24, 146, "근육 · 관절 컨디션", 27, w=700)
    for i, v in enumerate(("매우 좋음", "좋음", "보통", "나쁨", "매우 나쁨")):
        y = 196+i*70; on = i == 1; p.r(24, y, 342, 58, "btn" if on else "s1", 13); p.t(44, y+35, v, 16, "on" if on else "ink", 700 if on else 400)
    p.tabs(0)
def t_pick(p):
    title(p, "오늘 할 종목"); p.t(24, 118, "컨디션", 14, "ink2"); p.t(72, 118, "양호", 14, "good", 700); p.info(114, 113)
    for i, (n, kg, on) in enumerate((("스쿼트", "", 0), ("벤치프레스", "85", 1), ("데드리프트", "145", 1))):
        y = 158+i*142; p.line(y); p.t(24, y+46, n, 18, w=600)
        if kg: p.u(366, y+48, kg, "kg", 28, 14, a="end")
        for j, (v, w) in enumerate((("안 함", 78), ("근력", 78), ("볼륨", 78), ("경량", 78))): dim(p, 24+j*88, y+74, v, j == on, w)
    p.btn(676, "운동 시작"); p.tabs(0)
def head(p, n, kind, done, tot=9):
    p.prog(42, tot, done); p.t(24, 92, n, 19, w=700)
    x = {"벤치프레스": 122, "바벨 로우": 104}.get(n)   # 누르면 오늘 순서가 열리는 표시
    if x: p.path(f"M{x} 83 l5 5 l5 -5", "ink3", 2)
    p.t(366, 92, kind, 14, "ink2", a="end")
def t_warm(p):
    head(p, "벤치프레스", "워밍업", 2); p.u(195, 290, "60", "kg", 112, 20, a="middle"); p.barbell(400, (20,), 1.1)
    p.t(195, 484, "한쪽 20", 14, "ink2", a="middle"); p.t(195, 556, "3회", 28, w=700, a="middle"); p.btn(676, "세트 완료"); p.tabs(0)
def t_top(p):
    head(p, "벤치프레스", "탑세트", 4); p.u(195, 290, "85", "kg", 112, 20, a="middle"); p.barbell(400, (20, 10, 2.5), 1.1)
    p.t(195, 484, "한쪽 20 + 10 + 2.5", 14, "ink2", a="middle"); p.t(195, 556, "3회", 28, w=700, a="middle")
    p.t(188, 586, "2회 여유 남기기", 14, "ink2", a="middle"); p.info(258, 581); p.btn(676, "세트 완료"); p.tabs(0)
def t_log(p):
    head(p, "벤치프레스", "85 kg", 4); p.t(24, 186, "몇 회 했습니까", 16, "ink2")
    for x, v in ((24, "−"), (294, "+")): p.r(x, 214, 72, 72, "s2", 16); p.t(x+36, 260, v, 28, w=600, a="middle")
    p.t(195, 274, "3", 68, w=700, a="middle")
    p.t(24, 386, "몇 회 더 할 수 있었습니까", 16, "ink2"); p.info(202, 381); p.chips(410, ("0", "1", "2", "3", "4", "5+"), 2, h=56)
    p.t(24, 494, "더는 못 함", 13, "ink3"); p.t(366, 494, "여유 많음", 13, "ink3", a="end"); p.btn(676, "기록"); p.tabs(0)
def t_rest(p):
    head(p, "휴식", "", 5); p.t(195, 306, "2:36", 104, w=700, a="middle"); bar(p, 350, 156/180, "ink")
    p.t(24, 440, "다음", 14, "ink2"); p.t(24, 480, "벤치프레스 백오프", 18, w=600); p.u(24, 540, "80", "kg", 40, 16); p.t(366, 540, "3회", 24, w=600, a="end")
    p.t(24, 574, "한쪽 20 + 10", 14, "ink2")
    p.r(24, 676, 165, 58, "s2", 14); p.t(106, 712, "30초 더", 17, w=700, a="middle"); p.btn(676, "바로 시작", 201, 165); p.tabs(0)
def t_acc(p):
    head(p, "바벨 로우", "보조운동", 1, 4)
    for i, (w, r, st) in enumerate((("40", "10", 1), ("40", "10", 0), ("40", "", 2), ("40", "", 2))):
        y = 136+i*92; c = "ink" if st == 0 else "ink3"
        if st == 0: p.r(12, y, 366, 80, "s1", 16)
        p.t(36, y+49, w+" kg", 26 if st == 0 else 20, c, 700 if st == 0 else 400); p.t(300, y+49, (r or "8–12")+"회", 22 if st == 0 else 17, c, 600 if st == 0 else 400, "end")
        if st == 1: check(p, 336, y+42)
    p.t(24, 552, "운동 바꾸기", 15, "ink2"); p.t(366, 552, "세트 추가", 15, "ink2", a="end"); p.btn(676, "세트 완료"); p.tabs(0)
def t_order(p):
    title(p, "오늘 순서", "5 / 21세트"); y = 104
    for n, v, st in (("벤치프레스", "5 / 5", 1), ("데드리프트", "0 / 4", 0), ("바벨 로우", "0 / 4", 2), ("랫 풀다운", "0 / 4", 2), ("사이드 레터럴 레이즈", "0 / 4", 2)):
        if st == 0: p.r(12, y+4, 366, 72, "s1", 16)
        p.t(28, y+46, n, 17, "ink3" if st == 1 else "ink", 700 if st == 0 else 400); p.t(324, y+46, v, 16, "ink3" if st == 1 else "ink2", a="end")
        check(p, 340, y+41) if st == 1 else p.path(f"M346 {y+33} l7 7 l-7 7", "ink3", 2.5); y += 84
    p.t(24, 578, "종목 바꾸기", 15, "ink2"); p.t(366, 578, "운동 취소", 15, "ink2", a="end"); p.btn(676, "여기까지 저장"); p.tabs(0)
def t_stop(p):
    head(p, "벤치프레스", "백오프", 7); p.t(195, 316, "여기서 종료", 44, "warn", 700, "middle"); p.t(195, 362, "3회에서 2회로 떨어졌습니다", 16, a="middle"); p.info(195, 398)
    p.r(24, 676, 135, 58, "s2", 14); p.t(91, 712, "한 세트 더", 17, w=700, a="middle"); p.btn(676, "데드리프트로", 171, 195); p.tabs(0)
def t_sum(p):
    p.t(24, 70, "저장했습니다", 22, w=700); p.t(20, 190, "21", 92, w=700); p.t(150, 190, "세트", 18, "ink2")
    for i, (n, v, t, k) in enumerate((("스쿼트", 4, "4–6", 6), ("벤치프레스", 9, "5–8", 8), ("데드리프트", 4, "3–4", 4))):
        y = 290+i*92; p.t(24, y, n, 16); p.add(f'<text x="366" y="{y}" font-size="20" font-weight="700" fill="{p.c["ink"]}" text-anchor="end">{v}<tspan font-size="14" font-weight="400" fill="{p.c["ink2"]}"> / {t}</tspan></text>'); bar(p, y+18, v/k, "good")
    p.t(24, 244, "이번 주 80% 이상 세트", 14, "ink2"); p.btn(676, "확인"); p.tabs(0)

# ---------- 주간 · 설정 (D) ----------
def rows(p, items, y0, h):
    for i, (n, v, sub, ratio, col, warn) in enumerate(items):
        y = y0+i*h; p.line(y); base = y+h/2+(0 if ratio is not None else 6); p.t(24, base, n, 16)
        if warn: bang(p, 24+warn, base-5)
        if v == "on": p.r(318, base-19, 48, 28, "btn", 14); p.add(f'<circle cx="352" cy="{base-5}" r="11" fill="{p.c["on"]}"/>'); continue
        p.add(f'<text x="340" y="{base+1}" font-size="19" font-weight="700" fill="{p.c["ink"]}" text-anchor="end">{v}<tspan font-size="14" font-weight="400" fill="{p.c["ink2"]}">{sub}</tspan></text>'); chev(p, base-5)
        if ratio is not None: bar(p, base+18, ratio, col, w=316)
WEEK = [("훈련 블록", "2", " / 4주차", .5, "ink2", 0), ("스쿼트", "4", " / 4–6세트", 4/6, "good", 0), ("벤치프레스", "4", " / 5–8세트", .5, "warn", 94),
        ("데드리프트", "0", " / 3–4세트", 0, "warn", 94), ("등", "0", " / 6세트", 0, "warn", 34), ("어깨", "0", " / 6세트", 0, "warn", 48)]
def w_list(p): title(p, "이번 주", "10월 12일–18일"); rows(p, WEEK, 104, 104); p.tabs(1)
def w_pop(p):
    w_list(p); y = 104+2*104+68
    p.path(f"M118 {y+1} L111 {y+9} L125 {y+9} Z", "ink", 1); p.add(f'<path d="M118 {y-2} L109 {y+10} L127 {y+10} Z" fill="{p.c["ink"]}"/>')
    p.r(24, y+8, 236, 44, "ink", 10); p.t(40, y+36, "1세트 더 하면 목표를 채웁니다", 14, "bg", 600)
def w_block(p):
    back(p, "훈련 블록"); p.u(24, 190, "2", "주차", 88, 18); p.t(366, 190, "1사이클", 15, "ink2", a="end")
    for i in range(5):
        x = 24+i*70; p.r(x, 236, 62, 8, "ink" if i < 2 else "s2", 4); p.t(x+31, 270, f"{i+1}주" if i < 4 else "디로드", 13, "ink" if i == 1 else "ink3", 700 if i == 1 else 400, "middle")
    p.line(330); p.t(24, 376, "이번 주를 디로드로", 16); p.info(170, 370); chev(p, 370)
    p.line(410); p.t(24, 456, "사이클 초기화", 16); chev(p, 450); p.line(490); p.tabs(1)
SET = [("기준 1RM", "140 · 100 · 170", "", None, "", 0), ("바벨과 원판", "20", " kg", None, "", 0), ("1RM 계산기", "", "", None, "", 0), ("보조운동", "0", "종", None, "", 0),
       ("화면 켜 두기", "on", "", None, "", 0), ("백업과 초기화", "", "", None, "", 0), ("안내와 계산 근거", "", "", None, "", 0)]
def s_list(p): title(p, "설정"); rows(p, SET, 104, 86); p.tabs(3)
def s_rm(p):
    back(p, "기준 1RM")
    for i, (n, v) in enumerate((("스쿼트", "140"), ("벤치프레스", "100"), ("데드리프트", "170"))):
        y = 116+i*164; p.line(y); p.t(24, y+44, n, 16, "ink2")
        for x, s in ((24, "−"), (306, "+")): p.r(x, y+68, 60, 60, "s2", 14); p.t(x+30, y+107, s, 24, w=600, a="middle")
        p.u(195, y+116, v, "kg", 48, 16, a="middle")
    p.tabs(3)

# ---------- 기록 (C) ----------
def sheet(p, on):
    p.r(0, 420, W, 380, "s1", 24)
    for i, v in enumerate(("달력", "1RM", "세트", "컨디션")):
        x = 24+i*87; p.r(x, 444, 81, 38, "btn" if i == on else "s1", 10); p.t(x+40.5, 468.5, v, 15, "on" if i == on else "ink2", 700 if i == on else 400, "middle")
    p.tabs(2)
def lifts(p, vals, sel, y0=516, h=62):
    for i, (n, v, sub) in enumerate(vals):
        y = y0+i*h
        if i == sel: p.r(12, y, 366, h-8, "s2", 13)
        p.t(28, y+33, n, 16, "ink" if i == sel else "ink2", 600 if i == sel else 400)
        p.add(f'<text x="362" y="{y+34}" font-size="20" font-weight="700" fill="{p.c["ink"]}" text-anchor="end">{v}<tspan font-size="14" font-weight="400" fill="{p.c["ink2"]}">{sub}</tspan></text>')
def r_cal(p):
    p.t(24, 70, "10월", 22, w=700); p.path("M318 56 L311 63 L318 70", "ink2", 2.5); p.path("M358 56 L365 63 L358 70", "s2", 2.5); hit = DAYS
    for i, v in enumerate("월화수목금토일"): p.t(45+i*50, 112, v, 13, "ink3", a="middle")
    for d in range(1, 32):
        c = (d+2) % 7; r = (d+2)//7; x = 45+c*50; y = 158+r*54
        if d in hit: p.add(f'<circle cx="{x}" cy="{y-5}" r="20" fill="{p.c["tier"][DAYS[d]][0]}"/>')
        if d == 14: p.add(f'<circle cx="{x}" cy="{y-5}" r="23.5" fill="none" stroke="{p.c["ink"]}" stroke-width="2"/>')
        if d == 16: p.add(f'<circle cx="{x}" cy="{y-5}" r="19" fill="none" stroke="{p.c["ink3"]}" stroke-width="1.5"/>')
        p.t(x, y, str(d), 15, p.c["tier"][DAYS[d]][1] if d in hit else "ink" if d == 16 else "ink3", 700 if d in hit else 400, "middle")
    sheet(p, 0); p.t(24, 528, "14일 수요일", 14, "ink2"); p.t(104, 528, "양호", 14, p.c["tier"]["g"][1], 700); p.t(366, 528, "수정", 14, "ink2", a="end")
    p.t(24, 570, "벤치프레스", 19, w=700); p.u(24, 628, "85", "kg", 42, 16); p.t(366, 628, "3회", 22, w=600, a="end")
    p.line(656); p.t(24, 694, "백오프 80 kg", 15, "ink2"); p.t(366, 694, "3 · 3 · 3", 16, a="end")
def r_rm(p):
    p.t(24, 70, "벤치프레스", 22, w=700); p.t(366, 70, "+3 kg", 18, "good", 700, "end")
    for y in (150, 230, 310): p.line(y)
    p.path("M60 300 L330 170", "ink", 3.5); p.add(f'<circle cx="60" cy="300" r="5" fill="{p.c["ink"]}"/><circle cx="330" cy="170" r="8" fill="{p.c["ink"]}"/>')
    p.t(60, 280, "96.2", 15, "ink2", a="middle"); p.t(330, 146, "99.2", 22, w=700, a="middle"); p.t(60, 350, "10월 8일", 13, "ink3", a="middle"); p.t(330, 350, "10월 14일", 13, "ink3", a="middle")
    sheet(p, 1); lifts(p, (("스쿼트", "134.2", " kg"), ("벤치프레스", "99.2", " kg"), ("데드리프트", "–", "")), 1, h=58)
    p.line(698); p.t(28, 734, "3대 합", 16, "ink2"); p.info(90, 729); p.t(362, 736, "233.4 kg", 22, w=700, a="end")
def r_sets(p):
    p.t(24, 70, "벤치프레스", 22, w=700); y0, k = 340, 24
    p.r(24, y0-8*k, 342, 3*k, "s1", 6); p.t(36, y0-8*k+24, "목표 5–8세트", 13, "ink2")
    for i, (v, l) in enumerate(((0, "8/24"), (0, "8/31"), (0, "9/7"), (0, "9/14"), (0, "9/21"), (0, "9/28"), (3, "10/5"), (4, "이번 주"))):
        x = 45+i*43
        if v: p.r(x-11, y0-v*k, 22, v*k, "ink" if i == 7 else "ink3", 5); p.t(x, y0-v*k-10, str(v), 16, "ink", 700, "middle")
        else: p.r(x-11, y0-3, 22, 3, "s2", 1.5)
        p.t(x, 368, l, 12, "ink" if i == 7 else "ink3", a="middle")
    sheet(p, 2); lifts(p, (("스쿼트", "4", " / 4–6"), ("벤치프레스", "4", " / 5–8"), ("데드리프트", "0", " / 3–4")), 1)
def r_fit(p):
    p.t(24, 70, "컨디션과 수행", 22, w=700); p.info(168, 63); p.t(366, 70, "4 / 10회", 15, "ink2", a="end")
    p.t(24, 124, "처방보다 더 함", 13, "ink3"); p.line(230); p.t(24, 222, "처방대로", 13, "ink3"); p.t(24, 350, "처방보다 덜 함", 13, "ink3")
    for s, v in ((16, 0), (17, 0), (20, 1), (21, 1)): p.add(f'<circle cx="{24+342*(s-5)/20:.0f}" cy="{230-v*42}" r="8" fill="{p.c["good" if s > 19 else "ink2"]}"/>')
    p.t(24, 392, "피곤함", 13, "ink3"); p.t(366, 392, "좋음", 13, "ink3", a="end")
    sheet(p, 3); lifts(p, (("양호", "+1", "회"), ("보통", "0", "회"), ("주의", "–", ""), ("경고", "–", "")), -1, h=56)

SETS = [("today", "오늘 탭", 5, ((t_q, "고르면 다음 문항으로"), (t_pick, "추천이 미리 골라져 있음"), (t_warm, "워밍업"), (t_top, "탑세트"), (t_log, "탑세트 뒤 입력"), (t_rest, "휴식"), (t_stop, "반복이 떨어졌을 때"), (t_order, "종목 이름을 눌렀을 때"), (t_acc, "보조운동"), (t_sum, "저장 뒤 요약"))),
        ("record", "기록 탭", 4, ((r_cal, "날짜를 누르면 그날 기록"), (r_rm, "추정 1RM과 3대 합"), (r_sets, "주별 80% 이상 세트"), (r_fit, "컨디션과 수행"))),
        ("week-set", "주간 탭과 설정 탭", 5, ((w_list, "주간"), (w_pop, "느낌표를 눌렀을 때"), (w_block, "훈련 블록을 눌렀을 때"), (s_list, "설정"), (s_rm, "기준 1RM을 눌렀을 때")))]
def sheet_svg(name, ttl, cols, fs, c):
    g = 44; n = (len(fs)+cols-1)//cols; BW = 100+cols*W+(cols-1)*g; BH = 110+n*(H+80); o = []
    for i, (f, cap) in enumerate(fs):
        p = P(c); p.r(0, 0, W, H, "bg"); f(p); x = 50+i % cols*(W+g); y = 100+i//cols*(H+80)
        o.append(f'<clipPath id="k{i}"><rect width="{W}" height="{H}" rx="34"/></clipPath><g transform="translate({x},{y})"><g clip-path="url(#k{i})">{"".join(p.o)}</g></g><text x="{x+W/2}" y="{y+H+38}" font-size="19" fill="#33425E" text-anchor="middle">{cap}</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BW} {BH}" width="{BW}" height="{BH}" font-family="LevelUp, sans-serif"><style>{FONT}</style><rect width="{BW}" height="{BH}" fill="#C9D3E2"/><text x="50" y="64" font-size="32" font-weight="700" fill="#14274A">{ttl}</text>{"".join(o)}</svg>'
if __name__ == "__main__":
    render([(f"mix-{n}{s}", sheet_svg(n, t, k, fs, c)) for n, t, k, fs in SETS for s, c in (("", NAVY), ("-light", LIGHT))])
