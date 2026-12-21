"""e1RM 향상 팝업 카드 견본 3안 — SVG"""
F = "'IBM Plex Sans KR','Noto Sans CJK KR',sans-serif"
INK, INK2, INK3 = "#151920", "#454D59", "#6D7683"
BG, SURF, SURF2, LINE = "#F1F3F6", "#FFFFFF", "#E8EBF0", "#D4D9E1"
ACC, ACCS, GOOD, GOODS = "#0B4EA2", "#DCE7F7", "#1F7A44", "#DBEEE2"
PW, PH = 300, 600

def t(x, y, s, size=13, w=400, c=INK, anchor="start", extra=""):
    return f'<text x="{x}" y="{y}" font-family="{F}" font-size="{size}" font-weight="{w}" fill="{c}" text-anchor="{anchor}" {extra}>{s}</text>'

def phone(ox, oy, inner, title):
    return (f'<g transform="translate({ox},{oy})">'
            + t(PW/2, -18, title, 15, 700, INK, "middle")
            + f'<rect x="0" y="0" width="{PW}" height="{PH}" rx="34" fill="{BG}" stroke="#2B323C" stroke-width="6"/>'
            + f'<clipPath id="c{ox}"><rect x="3" y="3" width="{PW-6}" height="{PH-6}" rx="31"/></clipPath>'
            + f'<g clip-path="url(#c{ox})">{inner}</g></g>')

def summary_bg(dim=False, highlight=False):
    g = (f'<rect x="0" y="0" width="{PW}" height="70" fill="{SURF}"/>' + t(18, 42, "오늘의 3대 처방", 19, 700)
         + t(18, 60, "2사이클 · 3주차 · 12/21 (월)", 10, 400, INK3)
         + f'<rect x="14" y="86" width="{PW-28}" height="300" rx="10" fill="{SURF}" stroke="{LINE}"/>'
         + t(28, 108, "세션 저장 완료", 10.5, 600, INK3) + t(28, 124, "12/21 · 피로도 보통 20", 10.5, 400, INK3))
    tiles = [("15", "총 세트", INK), ("5", "≥80% 세트", INK), ("+2.9", "스쿼트 추정 1RM", GOOD)]
    for i, (v, l, c) in enumerate(tiles):
        x = 28 + i * 84
        hl = highlight and i == 2
        g += f'<rect x="{x}" y="136" width="76" height="62" rx="8" fill="{GOODS if hl else SURF}" stroke="{GOOD if hl else LINE}" stroke-width="{2 if hl else 1}"/>'
        g += t(x + 38, 164, v, 20, 700, c, "middle") + t(x + 38, 184, l, 8.5, 400, INK3, "middle")
        if hl:
            g += f'<rect x="{x+6}" y="128" width="64" height="16" rx="8" fill="{GOOD}"/>' + t(x + 38, 139.5, "최고 기록", 9, 700, "#fff", "middle")
    g += t(28, 222, "이번 주 목표", 11.5, 700)
    for i, (n, v, w, c) in enumerate([("스쿼트", "5 / 4–6", 0.83, GOOD), ("벤치프레스", "3 / 5–8", 0.38, "#B07A00"), ("데드리프트", "2 / 3–4", 0.5, ACC)]):
        y = 244 + i * 34
        g += t(28, y, n, 10.5, 600) + t(PW - 28, y, v, 10, 400, INK2, "end")
        g += f'<rect x="28" y="{y+7}" width="{PW-56}" height="6" rx="3" fill="{SURF2}"/><rect x="28" y="{y+7}" width="{(PW-56)*w:.0f}" height="6" rx="3" fill="{c}"/>'
    g += f'<rect x="28" y="340" width="{PW-56}" height="34" rx="8" fill="{ACC}"/>' + t(PW/2, 362, "다음 세션 준비", 12, 700, "#fff", "middle")
    g += (f'<rect x="0" y="{PH-56}" width="{PW}" height="56" fill="{SURF}"/><line x1="0" x2="{PW}" y1="{PH-56}" y2="{PH-56}" stroke="{LINE}"/>'
          + "".join(t(37 + i * 75, PH - 26, n, 11, 700 if i == 0 else 500, ACC if i == 0 else INK3, "middle") for i, n in enumerate(["오늘", "주간", "기록", "설정"])))
    if dim:
        g += f'<rect x="0" y="0" width="{PW}" height="{PH}" fill="#0A0E13" opacity=".55"/>'
    return g

def spark(x, y, w, h, pts, color):
    lo, hi = min(pts), max(pts)
    xs = [x + i * w / (len(pts) - 1) for i in range(len(pts))]
    ys = [y + h - (p - lo) / (hi - lo) * h for p in pts]
    d = "M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in zip(xs, ys))
    dots = "".join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{4 if i == len(pts)-1 else 2.5}" fill="{color}"/>' for i, (a, b) in enumerate(zip(xs, ys)))
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>' + dots

# A — 가운데 팝업 카드
a = summary_bg(dim=True)
cy = 150
a += f'<rect x="22" y="{cy}" width="{PW-44}" height="300" rx="16" fill="{SURF}"/>'
a += f'<rect x="22" y="{cy}" width="{PW-44}" height="92" rx="16" fill="{GOOD}"/><rect x="22" y="{cy+76}" width="{PW-44}" height="16" fill="{GOOD}"/>'
a += t(PW/2, cy + 30, "최고 기록 경신", 12, 700, "#fff", "middle", 'letter-spacing="1"')
a += t(PW/2, cy + 70, "스쿼트 142.9 kg", 24, 800, "#fff", "middle")
a += f'<rect x="{PW/2-44}" y="{cy+104}" width="88" height="24" rx="12" fill="{GOODS}"/>' + t(PW/2, cy + 121, "▲ 2.9 kg", 13, 700, GOOD, "middle")
a += t(PW/2, cy + 150, "지난 최고 140 kg (10/3)보다 높습니다", 11, 400, INK2, "middle")
a += spark(48, cy + 168, PW - 96, 50, [131, 134, 133, 137, 136, 140, 138, 142.9], GOOD)
a += t(PW/2, cy + 238, "추정 1RM · 오늘 탑세트 122.5 kg × 3회, 여유 2회", 9.5, 400, INK3, "middle")
a += f'<rect x="40" y="{cy+252}" width="{PW-80}" height="34" rx="8" fill="{ACC}"/>' + t(PW/2, cy + 274, "확인", 12.5, 700, "#fff", "middle")

# B — 아래에서 올라오는 시트
b = summary_bg(dim=True)
sy = PH - 56 - 196
b += f'<rect x="8" y="{sy}" width="{PW-16}" height="196" rx="18" fill="{SURF}"/>'
b += f'<rect x="{PW/2-18}" y="{sy+8}" width="36" height="4" rx="2" fill="{LINE}"/>'
b += f'<circle cx="44" cy="{sy+48}" r="18" fill="{GOODS}"/>' + t(44, sy + 54, "▲", 15, 700, GOOD, "middle")
b += t(72, sy + 42, "새 최고 기록 2개", 14, 800) + t(72, sy + 60, "오늘 두 종목이 기록을 넘었습니다", 10.5, 400, INK3)
for i, (n, v, d) in enumerate([("스쿼트", "142.9 kg", "+2.9"), ("벤치프레스", "106 kg", "+1.5")]):
    y = sy + 82 + i * 40
    b += f'<rect x="22" y="{y}" width="{PW-44}" height="32" rx="8" fill="{SURF2}"/>'
    b += t(34, y + 21, n, 11.5, 600) + t(PW - 84, y + 21, v, 12.5, 700, INK, "end") + t(PW - 34, y + 21, d, 11.5, 700, GOOD, "end")
b += t(PW/2, sy + 180, "닫기 ·  아래로 밀어도 닫힙니다", 10, 500, INK3, "middle")

# C — 팝업 없이 요약 카드 안에서 강조
c = summary_bg(highlight=True)
c += f'<rect x="14" y="396" width="{PW-28}" height="62" rx="10" fill="{GOODS}" stroke="{GOOD}" stroke-opacity=".4"/>'
c += t(28, 420, "스쿼트 추정 1RM 최고 기록", 11.5, 700, GOOD) + t(28, 440, "142.9 kg · 지난 최고 140 kg (10/3)", 10.5, 400, INK2)
c += t(PW - 28, 431, "기록 보기 ›", 10.5, 700, ACC, "end")

W, H = 3 * PW + 4 * 40, PH + 150
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
       f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>'
       + phone(40, 100, a, "A · 가운데 팝업 카드")
       + phone(40 + PW + 40, 100, b, "B · 아래에서 올라오는 시트")
       + phone(40 + 2 * (PW + 40), 100, c, "C · 팝업 없이 요약 카드에서 강조")
       + t(40, 36, "추정 1RM 최고 기록 알림 — 견본 3안 (숫자는 예시)", 18, 800)
       + '</svg>')
open("pr-popup-mockups.svg", "w", encoding="utf-8").write(svg)
print("ok", W, H)
