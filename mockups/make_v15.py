"""범용성 개선 견본 — 앱의 실제 CSS로 그린 화면 조각을 SVG(foreignObject)와 PNG로.
   새로 생기는 부분은 분홍 점선으로 표시합니다.
   실행: python3 mockups/make_v15.py  →  mockups/v15-기록.svg/png, mockups/v15-버튼.svg/png"""
import pathlib, re
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
APP = (ROOT.parent / "prescription.html").read_text(encoding="utf-8")
CSS = re.search(r"<style>(.*?)</style>", APP, re.S).group(1)
FONTS = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+KR:wght@400;500;600;700&family=Oswald:wght@400;500;600&display=swap">'
EXTRA = """
.sheet{display:flex; flex-wrap:wrap; width:1310px; box-sizing:border-box; gap:28px; padding:24px; background:#C9CED6; align-items:flex-start; font-family:var(--f-body)}
.phone{width:390px; background:var(--bg); border-radius:18px; overflow:hidden; box-shadow:0 10px 30px -12px rgba(0,0,0,.4)}
.ptitle{font:700 15px/1.3 var(--f-body); color:#151920; margin:0 0 10px; width:390px}
.ptitle span{display:block; font-weight:500; font-size:12.5px; color:#454D59; margin-top:3px}
.pin{padding:16px; display:flex; flex-direction:column; gap:14px}
.new{outline:2px dashed #E8507A; outline-offset:3px; border-radius:6px}
/* 새 요소 — 실제 구현 때 앱 CSS에 들어갈 것 */
.hist{margin-top:6px}
.hist > summary{cursor:pointer; list-style:none; font-size:12px; color:var(--ink-3); font-weight:600}
.hist > summary::-webkit-details-marker{display:none}
.hrow{white-space:nowrap; display:grid; grid-template-columns:78px 30px 1fr auto; gap:6px; font-size:12px; padding:5px 0; border-top:1px solid var(--line); align-items:baseline}
.hrow .m{font-size:11px; color:var(--ink-3)}
.hrow .e{font-family:var(--f-mono); color:var(--ink-2)}
.fakemenu{border:1px solid var(--line-2); border-radius:8px; background:var(--surface); box-shadow:0 8px 20px -10px rgba(0,0,0,.35); font-size:13px; overflow:hidden}
.fakemenu div{padding:7px 11px; border-top:1px solid var(--line)}
.fakemenu div:first-child{border-top:0; color:var(--ink-3)}
.setup .row{display:grid; gap:8px; padding:11px 0; border-top:1px solid var(--line)}
.setup .row:first-of-type{border-top:0; padding-top:2px}
.phone{position:relative}
.mwrap{position:absolute; inset:0; z-index:5; display:grid; place-items:center; padding:24px; background:rgba(10,14,19,.55)}
.mcard{width:100%; background:var(--surface); border-radius:14px; padding:18px; display:grid; gap:12px; box-shadow:0 24px 60px -20px rgba(0,0,0,.6)}
.mcard b.mt{font-size:15px}
.mcard p{margin:0; font-size:13.5px; color:var(--ink-2)}
.mcard ul{margin:0; padding-left:18px; font-size:13.5px; display:grid; gap:4px}
.mbtns{display:grid; grid-template-columns:1fr 1fr; gap:8px}
.pop{position:absolute; z-index:4; width:250px; background:var(--ink); color:var(--bg); font-size:12.5px; line-height:1.5; padding:9px 11px; border-radius:8px; box-shadow:0 8px 24px -10px rgba(0,0,0,.5)}
.pop::before{content:""; position:absolute; top:-6px; left:18px; border:6px solid transparent; border-top:0; border-bottom-color:var(--ink)}
"""

def tab(active):
    return ('<nav style="display:grid;grid-template-columns:repeat(4,1fr);background:var(--surface);border-top:1px solid var(--line)">' +
            "".join(f'<span class="tab" aria-selected="{str(n == active).lower()}" style="text-align:center">{n}</span>' for n in ["오늘", "주간", "기록", "설정"]) + '</nav>')

def mast():
    return '<header class="masthead"><div class="wrap"><div class="brand"><h1 style="font-size:23px">오늘의 3대 처방</h1></div><div class="mastmeta">2사이클 · 3주차 · 12/21 (월)</div></div></header>'

def phone(title, sub, inner, active, overlay=""):
    return (f'<div><p class="ptitle">{title}<span>{sub}</span></p><div class="phone">{mast()}<div class="pin">{inner}</div>{tab(active)}{overlay}</div></div>')

def modal(title, body, no, yes):
    return (f'<div class="mwrap"><div class="mcard new"><b class="mt">{title}</b>{body}'
            f'<div class="mbtns"><button class="btn">{yes}</button><button class="btn primary">{no}</button></div></div></div>')

# ---------------- 기록 탭 ----------------
def spark(pts, first_lbl, last_lbl, block_from):
    W, H, PL, PR, PT, PB = 600, 78, 58, 46, 12, 16
    lo, hi = min(pts) - 2, max(pts) + 2
    x = lambda i: PL + i * (W - PL - PR) / (len(pts) - 1)
    y = lambda v: PT + (hi - v) / (hi - lo) * (H - PT - PB)
    d = " ".join(("L" if i else "M") + f"{x(i):.1f} {y(v):.1f}" for i, v in enumerate(pts))
    bx = (x(block_from - 1) + x(block_from)) / 2
    s = f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" style="display:block;width:100%;height:78px;overflow:visible">'
    s += f'<rect x="{bx:.1f}" y="0" width="{W-PR-bx:.1f}" height="{H-PB+2}" fill="var(--accent-soft)" opacity=".6"/>'
    s += f'<path d="{d}" fill="none" stroke="var(--accent)" stroke-width="2" vector-effect="non-scaling-stroke"/>'
    for i, v in enumerate(pts):
        s += f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="{4.5 if i == len(pts)-1 else 3}" fill="var(--accent)" stroke="var(--surface)" stroke-width="2"/>'
    s += (f'<g class="new"><text x="{PL-8}" y="{y(pts[0])+4:.1f}" text-anchor="end" fill="var(--ink-2)" font-family="IBM Plex Mono, monospace" font-size="13">{pts[0]}</text></g>'
          f'<text x="{W-PR+8}" y="{y(pts[-1])+4:.1f}" fill="var(--ink-2)" font-family="IBM Plex Mono, monospace" font-size="13">{pts[-1]}</text>'
          f'<text x="{PL}" y="{H-3}" fill="var(--ink-3)" font-family="IBM Plex Mono, monospace" font-size="11">{first_lbl}</text>'
          f'<text x="{W-PR}" y="{H-3}" text-anchor="end" fill="var(--ink-3)" font-family="IBM Plex Mono, monospace" font-size="11">{last_lbl}</text></svg>')
    return s

def hrow(date, mode, sets, e):
    return f'<div class="hrow"><span class="mono">{date}</span><span class="m">{mode}</span><span class="mono">{sets}</span><span class="e">{e}</span></div>'

squat = [131.5, 133.0, 132.5, 134.5, 136.0, 138.5, 140.2]
log_e1 = ('<div class="card"><h2>추정 1RM 추이</h2><p class="verdict">이번 블록(2사이클) — 스쿼트 <b>+4.2kg</b> · 벤치 <b>+2.5kg</b> · 데드 볼륨만</p>'
    '<div class="spark"><div class="spark-head"><b>스쿼트</b><span>+8.7 kg · 7회</span></div>' + spark(squat, "11/02", "12/18", 4) +
    '<details class="hist new" open><summary>기록 9회 ▴</summary>' +
    hrow("12/18 (금)", "근력", "122.5×3 @2", "140.2") + hrow("12/15 (화)", "볼륨", "105×8 @3 · 8·8·7", "–") +
    hrow("12/11 (금)", "근력", "120×3 @2", "138.5") + hrow("12/08 (화)", "경량", "92.5×5 ×3", "–") +
    hrow("12/04 (금)", "근력", "120×3 @1", "136.0") + '<div class="hrow"><span class="muted" style="grid-column:1/-1;font-size:11.5px">… 4회 더</span></div></details></div>'
    '<div class="spark"><div class="spark-head"><b>벤치프레스</b><span>+5.0 kg · 6회</span></div>' + spark([92.5, 93.0, 95.0, 94.5, 96.0, 97.5], "11/03", "12/17", 3) +
    '<details class="hist"><summary>기록 6회 ▾</summary></details></div>'
    '<div class="spark"><div class="spark-head"><b>데드리프트</b><span>기록 0회</span></div>'
    '<p class="muted new" style="font-size:12.5px;margin:6px 0 2px">볼륨 기록은 추이에서 뺍니다 (추정 오차가 큼)</p>'
    '<details class="hist"><summary>기록 3회 ▾</summary></details></div>'
    '<div class="legend"><span><i class="sw" style="background:var(--accent-soft)"></i>이번 블록</span><span>반복+여유 8 이하 탑세트만</span></div></div>')

def bars():
    W, L, R, rowH, top = 380, 70, 4, 58, 8
    slot = (W - L - R) / 8; bw = 14
    weeks = ["10/27", "11/3", "11/10", "11/17", "11/24", "12/1", "12/8", "이번 주"]
    data = {"squat": ([5, 4, 0, 5, 3, 5, 4, 2], [0, 4, 6, 0, 4, 0, 4, 0], (4, 6), "스쿼트"),
            "bench": ([6, 5, 3, 6, 5, 7, 6, 3], [4, 0, 4, 0, 4, 0, 4, 0], (5, 8), "벤치프레스"),
            "deadlift": ([0, 0, 0, 0, 0, 0, 0, 0], [3, 3, 0, 3, 3, 3, 3, 3], (3, 4), "데드리프트")}
    s = f'<svg class="wbars" viewBox="0 0 {W} {top+rowH*3+18}">'
    for r, k in enumerate(["squat", "bench", "deadlift"]):
        hv, vol, t, nm = data[k]
        mx = max(t[1] + 1, max(hv) + 1, max(vol) + 1)
        base = top + r * rowH + rowH - 14; h = rowH - 22
        Y = lambda v: base - v / mx * h
        s += (f'<rect x="{L}" y="{Y(t[1]):.1f}" width="{W-L-R}" height="{Y(t[0])-Y(t[1]):.1f}" fill="var(--good)" fill-opacity=".14"/>'
              f'<line x1="{L}" x2="{W-R}" y1="{base}" y2="{base}" stroke="var(--line-2)"/>'
              f'<text x="0" y="{base-h/2+4:.1f}" font-size="12.5" font-weight="600" fill="var(--ink)">{nm}</text>'
              f'<text x="0" y="{base-h/2+19:.1f}" font-size="11" fill="var(--ink-3)">목표 {t[0]}–{t[1]}</text>')
        for j in range(8):
            cx = L + slot * j + slot / 2 - 4; v = hv[j]; vv = vol[j]
            fill = "var(--good)" if v >= t[0] else "var(--warn)" if v > 0 else "var(--line)"
            op = ' fill-opacity="0.55"' if j == 7 else ""
            s += f'<rect x="{cx-bw/2:.1f}" y="{Y(v):.1f}" width="{bw}" height="{base-Y(v):.1f}" rx="3" fill="{fill}"{op}/>'
            if v: s += f'<text x="{cx:.1f}" y="{Y(v)-3:.1f}" font-size="11" text-anchor="middle" fill="var(--ink-2)">{v}</text>'
            if vv:
                vx = cx + bw / 2 + 2
                s += (f'<g class="new"><rect x="{vx:.1f}" y="{Y(vv):.1f}" width="6" height="{base-Y(vv):.1f}" rx="2" fill="none" stroke="var(--accent)" stroke-width="1.5"/>'
                      f'<text x="{vx+3:.1f}" y="{Y(vv)-3:.1f}" font-size="9.5" text-anchor="middle" fill="var(--accent)">{vv}</text></g>')
    for j, w in enumerate(weeks):
        s += f'<text x="{L+slot*j+slot/2:.1f}" y="{top+rowH*3+13}" font-size="10.5" text-anchor="middle" fill="var(--ink-3)">{w}</text>'
    return s + "</svg>"

log_bars = ('<div class="card"><h2>주별 ≥80% 세트</h2><p class="verdict">최근 4주 목표 하한 달성 — 스쿼트 <b>3/4</b> · 벤치 <b>4/4</b> · 데드 <b>0/4</b></p>' + bars() +
    '<div class="legend"><span><i class="sw" style="background:var(--good);opacity:.25"></i>목표 범위</span><span><i class="sw" style="background:var(--good)"></i>달성</span>'
    '<span><i class="sw" style="background:var(--warn)"></i>미달</span><span class="new"><i class="sw" style="border:1.5px solid var(--accent)"></i>볼륨 세트</span></div></div>')

total3 = ('<div class="card new"><h2>3대 합</h2><p class="sub">종목별 최고 추정 1RM의 합입니다.</p>'
    '<div class="total3"><div class="sum"><b>377.7</b><span>kg</span></div><div class="lifts">'
    '<div class="one"><b class="mono">140.2</b><span>스쿼트 12/18</span></div>'
    '<div class="one"><b class="mono">97.5</b><span>벤치 12/17</span></div>'
    '<div class="one"><b class="mono">140</b><span>데드 10/30</span></div></div></div></div>')

week = ('<div class="card"><h2>이번 주 ≥80% 세트</h2><p class="sub">주 시작: 월요일</p>'
    '<div class="meter"><div class="meter-head"><b>스쿼트<button class="warnmark" aria-expanded="true">!</button></b><span class="v">2 / 목표 4–6세트<span class="new" style="color:var(--accent)"> · 볼륨 4</span></span></div>'
    '<div class="track"><div class="fill low" style="width:33%"></div><div class="zone" style="left:66%"></div></div></div>'
    '<div class="meter"><div class="meter-head"><b>벤치프레스</b><span class="v">6 / 목표 5–8세트</span></div><div class="track"><div class="fill ok" style="width:75%"></div><div class="zone" style="left:62.5%"></div></div></div>'
    '<div class="meter"><div class="meter-head"><b>데드리프트</b><span class="v">0 / 목표 3–4세트<span class="new" style="color:var(--accent)"> · 볼륨 3</span></span></div><div class="track"><div class="fill" style="width:0"></div><div class="zone" style="left:75%"></div></div></div>'
    '<div class="meter"><div class="meter-head"><b class="muted">보조운동</b><span class="v">9세트 (참고용, 목표 없음)</span></div></div></div>')

# ---------------- 버튼 ----------------
def seg(opts, on):
    return '<div class="modeseg">' + "".join(f'<button aria-pressed="{str(o == on).lower()}">{o}</button>' for o in opts) + '</div>'

O = ["1RM", "최근 세트", "나중에"]
setup = ('<div class="card setup new"><h2>기준 무게 정하기</h2>'
    '<div class="row"><b>스쿼트</b>' + seg(O, "1RM") + '<label class="fld">1RM (kg)<input type="number" value="100"></label></div>'
    '<div class="row"><b>벤치프레스</b>' + seg(O, "최근 세트") +
    '<div class="calcrow"><label class="fld">무게<input type="number" value="60"></label><label class="fld">반복<input type="number" value="5"></label>'
    '<label class="fld">남은 여유<select><option>2회</option></select></label></div>'
    '<div class="logout">추정 1RM <b class="mono">70 kg</b></div>'
    '<p class="muted" style="font-size:12px;margin:0">처음이면 빈 봉부터 5회씩 올리다, 두세 번 더 할 수 있겠다 싶은 세트를 넣으세요.</p></div>'
    '<div class="row"><b>데드리프트</b>' + seg(O, "나중에") + '</div>'
    '<button class="btn primary block">저장</button></div>'
    '<div class="card" style="opacity:.45"><h2>1 · 운동 전 피로도</h2><p class="sub" style="margin:0">수면 시간 …</p></div>')

rir = ('<article class="rx" style="--stripe:var(--accent)"><div class="rx-head"><h3>스쿼트</h3><span class="badge">근력</span></div><div class="rx-body">'
    '<div class="setline"><div class="kg"><b>117.5</b><i>kg</i></div><div class="setmeta"><span class="t">3회 × 1세트 · RPE 7 (3RIR)</span><span class="s">1RM 140kg의 83%</span></div></div>'
    '<div class="logrow"><label class="fld">탑세트 실제 반복수<input type="number" value="3"></label>'
    '<label class="fld">끝냈을 때 남은 여유(RIR)<select class="new"><option>선택</option></select></label>'
    '<button class="btn big primary">수행 완료</button></div>'
    '</div></article>'
    '<button type="button" class="rxrow"><b>벤치프레스</b><span class="v">80kg</span><span class="st">대기</span></button>'
    '<button type="button" class="rxrow"><b>보조운동 2개</b><span class="v"></span><span class="st">0 / 6</span></button>'
    '<button class="btn primary block">이 세션 저장</button>'
    '<button class="btn sm ghost cancelbtn">오늘 운동 취소</button>'
    )

scard = ('<div class="card"><div class="scard" style="border-top:0;padding-top:0"><div class="sc-head"><b>12/18 (금)</b><span class="badge good">양호 22</span><span class="sc-hs">≥80% 5세트</span></div>'
    '<div class="sc-lines"><div>스쿼트 <span class="mono">122.5×3 @2</span> <span class="muted">· 백오프 3·3·3·3</span></div></div>'
    '<div class="sc-foot"><button class="btn sm">수정</button><button class="btn sm ghost">삭제</button></div></div></div>')
todaybg = ('<div class="progress"><div class="ph"><span>세션 진행</span><b>6 / 9세트</b></div><div class="track"><div class="fill" style="width:66%"></div></div></div>'
    '<button type="button" class="rxrow done"><b>벤치프레스</b><span class="v">80kg</span><span class="st">완료 ✓</span></button>'
    '<button type="button" class="rxrow"><b>스쿼트</b><span class="v">117.5kg</span><span class="st">대기</span></button>'
    '<button type="button" class="rxrow"><b>보조운동 2개</b><span class="v"></span><span class="st">3 / 6</span></button>'
    '<button class="btn primary block">이 세션 저장</button>')
setbg = ('<div class="card"><div class="modeseg"><button class="btn sm">JSON 복사</button><button class="btn sm">예시 데이터 지우기</button>'
    '<button class="btn sm">진행 중 입력 비우기</button><button class="btn sm">전체 초기화</button></div></div>')
weekpop = '<div class="pop new" style="top:236px;left:72px">근력 세트가 목표(4세트)보다 적습니다. 볼륨 4세트는 따로 셉니다.</div>'

SHEETS = {
    "v15-기록": [phone("① 기록 탭 · 추정 1RM 추이", "첫 값 표시 · 볼륨은 추이에서 제외 · 종목별 기록 목록", log_e1, "기록"),
                 phone("② 기록 탭 · 3대 합 · 주별 세트", "3대 합은 기록(최고 추정 1RM) · 볼륨 세트는 테두리 막대", total3 + log_bars, "기록"),
                 phone("③ 주간 탭 · '!' 팝오버", "'!'를 눌렀을 때만 말풍선 · 바깥을 누르면 닫힘", week, "주간", weekpop)],
    "v15-버튼": [phone("④ 첫 실행 · 기준 무게 정하기", "피로도 위에 한 번만 · 종목마다 셋 중 하나", setup, "오늘"),
                 phone("⑤ 남은 여유 고르기", "RIR은 '선택'에서 시작 · 목록은 카드 위에 겹쳐 열림(카드 크기 그대로)", rir, "오늘",
                       '<div class="fakemenu new" style="position:absolute;z-index:4;top:312px;left:150px;width:200px"><div>선택</div><div>0회 · 더는 못 함</div><div>1회</div><div>2회</div><div>3회</div><div>4회</div><div>5회 이상</div></div>'),
                 phone("⑥ 저장 확인 모달", "확정 안 된 입력이 있을 때만", todaybg, "오늘",
                       modal("기록되지 않는 항목", "<ul><li>스쿼트 탑세트 — [수행 완료] 안 누름</li><li>랫 풀다운 — ✓ 없음</li></ul>", "돌아가기", "그대로 저장")),
                 phone("⑦ 세션 삭제 모달", "기록 탭 세션 카드의 [삭제]", scard, "기록",
                       modal("12/18 세션을 지울까요?", "<p>되돌릴 수 없습니다.</p>", "취소", "삭제")),
                 phone("⑧ 전체 초기화 모달", "진행 중 입력 비우기도 같은 모양", setbg, "설정",
                       modal("전체 초기화", "<p>세션 <b>23건</b>과 기준 1RM이 모두 지워집니다.</p>", "취소", "초기화"))],
}

def page(body, dark):
    theme = ' data-theme="dark"' if dark else ""
    return f'<!doctype html><html{theme}><head><meta charset="utf-8">{FONTS}<style>{CSS}{EXTRA}</style></head><body style="margin:0;background:#C9CED6">{body}</body></html>'

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, panels in SHEETS.items():
        body = '<div class="sheet">' + "".join(panels) + '</div>'
        for dark in (False, True):
            p = b.new_page(viewport={"width": 1300, "height": 1000}, device_scale_factor=2)
            p.set_content(page(body, dark), wait_until="domcontentloaded"); p.wait_for_timeout(2500)
            box = p.locator(".sheet").bounding_box()
            out = ROOT / (name + ("-dark" if dark else "") + ".png")
            p.locator(".sheet").screenshot(path=str(out))
            if not dark:   # SVG: 같은 HTML을 foreignObject로 감싼 원본
                w, h = int(box["width"]), int(box["height"])
                svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
                       f'<foreignObject width="{w}" height="{h}"><div xmlns="http://www.w3.org/1999/xhtml">'
                       f'<style>{CSS}{EXTRA}</style>{body}</div></foreignObject></svg>')
                (ROOT / (name + ".svg")).write_text(svg, encoding="utf-8")
            p.close()
    b.close()
print("ok")
