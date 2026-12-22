"""오늘의 3대 처방 — 회귀 테스트 (Playwright)

실행: python3 tests/e2e.py            # 전체
      python3 tests/e2e.py acc        # 이름에 'acc'가 들어간 테스트만
      python3 tests/e2e.py -j 1       # 나누지 않고 하나씩 (기본은 다섯 묶음을 동시에)
      RX_APP=site/index.html python3 tests/e2e.py   # 사이트 빌드 결과물 검증
각 테스트는 localStorage에 상태를 직접 주입하고 시계를 고정해 결정적으로 동작한다.
"""
import json, os, pathlib, subprocess, sys, traceback
from datetime import datetime
from playwright.sync_api import sync_playwright

APP = (pathlib.Path(__file__).resolve().parent.parent / os.environ.get("RX_APP", "prescription.html")).as_uri()
LS_KEY = "rx3-state-v3"

def check(cond, msg):
    if not cond: raise AssertionError(msg)

def state(anchor="2026-10-05", deload_week=None, sessions=None, draft=None, rm=None, cycle=1, rm_set=True, known=None):
    """rm_set=True: 기준 무게를 정한 기존 사용자(기본). None: 두 필드를 넣지 않음(예전 버전 저장 → migrate가 판단)."""
    cfg = {"barKg": 20, "oneRM": rm or {"squat": 140, "bench": 100, "deadlift": 170},
           "deloadAnchor": anchor, "deloadWeek": deload_week, "cycle": cycle}
    if rm_set is not None:
        cfg["rmSet"] = rm_set
        cfg["rmKnown"] = known or {"squat": rm_set, "bench": rm_set, "deadlift": rm_set}
    return {"v": 3, "updatedAt": 1, "config": cfg, "sessions": sessions or [], "draft": draft}

def sess(id, date, lifts, acc=None, tier="neutral", score=20):
    return {"id": id, "date": date, "tier": tier, "score": score, "acc": acc or [], "lifts": lifts}

def lift(weight, reps, rir, mode="strength", back=None, pct=85):
    return {"weight": weight, "reps": reps, "rir": rir, "mode": mode, "pct": pct, "backReps": back or [],
            "e1rm": round(weight * (1 + (reps + rir) / 30) * 10) / 10, "surplus": 0}

class App:
    def __init__(self, browser, tz=None, width=820):
        self.browser = browser
        self.ctx = None
        self.errors = []
        self.new_context(viewport={"width": width, "height": 950}, timezone_id=tz)

    def new_context(self, **opts):
        """브라우저 문맥을 (다시) 만든다. 웹 글꼴은 항상 막아 인터넷 속도와 무관하게 동작한다."""
        if self.ctx: self.ctx.close()
        opts.setdefault("viewport", {"width": 820, "height": 950})
        self.ctx = self.browser.new_context(**opts)
        self.ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
        self.ctx.route("**/fonts.gstatic.com/**", lambda r: r.abort())
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(4000)
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))

    def open(self, when, st=None):
        p = self.page
        p.clock.set_fixed_time(datetime.fromisoformat(when + "T12:00:00"))
        if st is not None:
            p.goto(APP); p.wait_for_load_state()
            p.evaluate("([k,v]) => localStorage.setItem(k, v)", [LS_KEY, json.dumps(st)])
        p.goto(APP); p.wait_for_load_state(); p.wait_for_timeout(120)
        return p

    def reload(self):
        self.page.reload(); self.page.wait_for_load_state(); self.page.wait_for_timeout(120)

    def stored(self):
        return json.loads(self.page.evaluate("k => localStorage.getItem(k)", LS_KEY))

    def tab(self, name):
        self.page.click(f'[data-tab="{name}"]'); self.page.wait_for_timeout(60)

    def readiness(self, v=4):
        for k in ["sleepDur", "sleepQual", "soreness", "stress", "energy"]:
            self.page.click(f'[data-q="{k}"][data-v="{v}"]')

    def start_workout(self):
        b = self.page.locator("#startWorkout")
        if b.count(): b.click(); self.page.wait_for_timeout(450)

    def focus(self, key):
        b = self.page.locator(f"[data-focus='{key}']")
        if b.count(): b.click(); self.page.wait_for_timeout(60)

    def pick(self, lift, mode):
        d = self.page.locator("#p-today details[data-key='pick']")
        if d.count() and not d.evaluate("e=>e.open"):
            d.locator("summary").click(); self.page.wait_for_timeout(40)
        self.page.click(f'[data-pick="{lift}"][data-m="{mode}"]'); self.page.wait_for_timeout(60)

    def log_top(self, lift, reps, rir=None):
        """rir=None: 카드의 목표 여유(…(nRIR))를 고름 — 목표대로 했다는 뜻."""
        p = self.page
        if rir is None:
            rir = p.eval_on_selector(f'[data-log="{lift}"][data-f="rir"]',
                "s => s.closest('.rx').querySelector('.setmeta .t').textContent.match(/\\((\\d)RIR\\)/)[1]")
        p.fill(f'[data-log="{lift}"][data-f="reps"]', str(reps))
        p.select_option(f'[data-log="{lift}"][data-f="rir"]', str(rir))
        p.click(f'[data-apply="{lift}"]'); p.wait_for_timeout(60)

    def log_back(self, lift, i, reps):
        sel = f'[data-back="{lift}"][data-i="{i}"]'
        self.page.fill(sel, str(reps)); self.page.dispatch_event(sel, "change"); self.page.wait_for_timeout(60)

    def save(self):
        self.page.click("#saveSession"); self.page.wait_for_timeout(150)

    def week_text(self):
        self.tab("week")
        return self.page.inner_text("#p-week")

# ───────────────────────── 기존 기능 회귀 ─────────────────────────
def test_core_flow_save_and_summary(app):
    p = app.open("2026-10-07", state())
    check(p.locator("[data-pick]").count() == 0, "피로도 입력 전에 종목 선택이 보임")
    app.readiness(4); app.start_workout()
    check(p.locator("[data-q]").count() == 0, "운동 시작 후에도 피로도 입력란이 남음")
    app.pick("squat", "strength")
    check(p.locator(".wset").count() >= 3, "워밍업 세트가 없음")
    app.log_top("squat", 3); app.log_back("squat", 0, 3); app.save()
    check(p.locator("#sumCard").is_visible(), "저장 후 요약 카드가 없음")
    last = app.stored()["sessions"][-1]["lifts"]["squat"]
    check(last["backReps"] == [3], f"백오프 기록이 틀림: {last}")
    p.click("#nextSession"); p.wait_for_timeout(450)
    check(p.locator("[data-q]").count() == 25, "다음 세션 준비 후 피로도 입력이 돌아오지 않음")

def test_cancel_workout(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3)
    p.click("#cancelWorkout"); p.wait_for_timeout(60)
    check(p.locator("#modalWrap #cancelConfirm").is_visible(), "기록한 세트가 있는데 확인 모달 없이 취소됨")
    p.click("#cancelYes"); p.wait_for_timeout(500)
    check(p.locator("[data-q]").count() == 25 and len(app.stored()["sessions"]) == 0, "취소 후 처음으로 돌아가지 않음")

def test_deload_rollover_and_cycle(app):
    app.open("2026-10-14", state(anchor="2026-09-07", deload_week="2026-10-05"))
    t = app.week_text()
    check("2사이클 · 1주차" in t, f"디로드 후 2사이클 1주차가 아님: {t[:120]}")

def test_log_tab_renders(app):
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2, back=[3, 3])}),
          sess("b", "2026-10-06", {"bench": lift(85, 3, 2)}, [{"name": "바벨 로우", "group": "back", "sets": [{"w": 60, "r": 10}]}])]
    p = app.open("2026-10-07", state(sessions=ss))
    app.tab("log")
    check(p.locator("#calVerdict").count() == 1 and p.locator(".wbars").count() == 1, "기록 탭 그림이 그려지지 않음")

def test_restore(app):
    p = app.open("2026-10-07", state())
    app.tab("set")
    p.locator("#p-set details[data-key='data'] summary").click(); p.wait_for_timeout(60)
    bk = state(sessions=[sess("r1", "2026-09-01", {"bench": lift(80, 5, 2)})])
    p.fill("#restoreIn", json.dumps({"config": bk["config"], "sessions": bk["sessions"]}))
    p.click("#restoreCheck"); p.wait_for_timeout(60); p.click("#restoreApply"); p.wait_for_timeout(100)
    check(len(app.stored()["sessions"]) == 1, "복원되지 않음")

# ───────────────────────── v13 ─────────────────────────
def test_readiness_has_no_kind_badges(app):
    p = app.open("2026-10-07", state())
    check(p.locator(".q-head .badge").count() == 0, "피로도 문항 옆 객관·주관 표시가 남아 있음")

def rx_of(p):
    return {"kg": p.inner_text(".rx .kg b"), "meta": p.inner_text(".rx .setmeta")}

def test_intensity_ranges_by_tier(app):
    # 1RM 스쿼트 140 · 근력: 양호 85%(119→원판 120) / 경고 80%, 볼륨 75% / 70%, 경량 70% / 60%
    cases = [(5, "strength", "120"), (1, "strength", "112.5"), (5, "volume", "105"), (1, "volume", "97.5"),
             (5, "light", "97.5"), (1, "light", "85")]
    for v, mode, kg in cases:
        p = app.open("2026-10-07", state())
        app.readiness(v); app.start_workout(); app.pick("squat", mode)
        got = rx_of(p)
        check(got["kg"] == kg, f"{mode} 피로도 {v}점대 무게가 {kg}가 아님: {got}")
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    check("3회" in rx_of(p)["meta"], "근력 탑세트 반복이 3회가 아님")
    app.pick("squat", "volume")
    check("8회" in rx_of(p)["meta"], "볼륨 탑세트 반복이 8회가 아님")

def test_strength_backoff_counts_volume_does_not(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3); app.log_back("squat", 0, 3)
    app.pick("bench", "volume"); app.focus("bench"); app.log_top("bench", 8); app.log_back("bench", 0, 8)
    app.save()
    rec = app.stored()["sessions"][-1]["lifts"]
    check(rec["squat"]["backPct"] == 80 and rec["bench"]["backPct"] < 80, f"백오프 강도 저장이 틀림: {rec}")
    check(p.inner_text("#sumCard .tiles").split("\n")[2] == "2", "≥80% 세트는 근력 스쿼트 탑+백오프 2세트여야 함")

def test_legacy_records_keep_counts_and_edit(app):
    old_vol = {"weight": 112.5, "reps": 5, "rir": 2, "mode": "volume", "pct": 80, "backReps": [5, 5], "e1rm": 140}
    old_str = {"weight": 120, "reps": 3, "rir": 2, "mode": "strength", "pct": 85, "backReps": [3, 3], "e1rm": 140}
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-06", {"squat": old_vol, "bench": old_str})]))
    app.tab("log")
    p.locator("#p-log details[data-key='log'] summary").click(); p.wait_for_timeout(60)
    check("≥80% 4세트" in p.inner_text("#sc-a"), f"이전 기록의 ≥80% 세트(볼륨 탑1 + 근력 탑1·백오프2)가 바뀜: {p.inner_text('#sc-a')}")
    p.click("[data-edit='a']"); p.fill("[data-ef='reps'][data-lift='bench']", "5"); p.click("[data-esave='a']"); p.wait_for_timeout(80)
    b = app.stored()["sessions"][0]["lifts"]["bench"]
    check(b["surplus"] == 2, f"이전 기록 수정 시 여유 반복 계산이 틀림: {b}")

def test_acc_spacing_variants_are_one_exercise(app):
    hist = [sess("a", "2026-10-01", {}, [{"name": "랫풀다운", "group": "back", "sets": [{"w": 50, "r": 10}]}]),
            sess("b", "2026-10-02", {}, [{"name": "랫 풀다운", "group": "back", "sets": [{"w": 50, "r": 11}]}]),
            sess("c", "2026-10-03", {}, [{"name": "랫 풀 다운", "group": "back", "sets": [{"w": 50, "r": 9}]}])]
    p = app.open("2026-10-07", state(sessions=hist))
    names = {a["name"] for s in app.stored()["sessions"] for a in s["acc"]}
    check(len(names) == 1, f"띄어쓰기만 다른 기록이 하나로 합쳐지지 않음: {names}")
    app.readiness(4); app.start_workout(); app.focus("acc")
    p.click("#accAdd"); p.wait_for_timeout(60)
    j = p.locator(".acc").count() - 1
    p.fill(f"[data-acc='{j}'][data-f='name']", " 랫풀 다운 "); p.dispatch_event(f"[data-acc='{j}'][data-f='name']", "change"); p.wait_for_timeout(60)
    check(p.locator(f"[data-acc='{j}'][data-f='name']").input_value() == list(names)[0], "입력한 이름이 기존 표기로 맞춰지지 않음")
    check(p.locator(f"[data-aw='{j}'][data-s='0']").input_value() == "50", "띄어쓰기가 달라 지난 기록을 못 찾음")

def test_acc_rename_to_spacing_variant_merges(app):
    hist = [sess("a", "2026-10-01", {}, [{"name": "페이스풀", "group": "shoulder", "sets": [{"w": 20, "r": 12}]}]),
            sess("b", "2026-10-03", {}, [{"name": "덤벨 컬", "group": "other", "sets": [{"w": 10, "r": 12}]}])]
    p = app.open("2026-10-07", state(sessions=hist))
    app.tab("set")
    p.locator("#p-set details[data-key='lib'] summary").click(); p.wait_for_timeout(60)
    row = p.locator(".librow", has_text="덤벨 컬")
    row.locator("input").fill("페이스 풀"); row.locator("button").click(); p.wait_for_timeout(80)
    names = sorted(a["name"] for s in app.stored()["sessions"] for a in s["acc"])
    check(names == ["페이스풀", "페이스풀"], f"띄어쓰기만 다른 기존 이름으로 합쳐지지 않음: {names}")

def test_acc_new_name_matches_default_spelling(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.focus("acc")
    p.click("#accAdd"); p.wait_for_timeout(60)
    j = p.locator(".acc").count() - 1
    p.fill(f"[data-acc='{j}'][data-f='name']", "사이드레터럴레이즈"); p.dispatch_event(f"[data-acc='{j}'][data-f='name']", "change"); p.wait_for_timeout(60)
    check(p.locator(f"[data-acc='{j}'][data-f='name']").input_value() == "사이드 레터럴 레이즈", "기본 목록 표기로 맞춰지지 않음")
    check(p.locator(f"[data-acc='{j}'][data-f='group']").input_value() == "shoulder", "부위가 자동 지정되지 않음")

# ───────────────────────── v14 ─────────────────────────
def test_cycle_reset(app):
    p = app.open("2026-10-14", state(anchor="2026-09-28", cycle=4))
    app.tab("week")
    btn = p.locator("#p-week .blockcard > #cycleReset")
    check(btn.count() == 1 and btn.inner_text().strip() == "" and btn.get_attribute("aria-label") == "사이클 초기화",
          "사이클 초기화가 블록 카드의 아이콘 버튼이 아님")
    cb, bb = p.locator("#p-week .blockcard").bounding_box(), btn.bounding_box()
    check(bb["y"] - cb["y"] < 20 and (cb["x"] + cb["width"]) - (bb["x"] + bb["width"]) < 20, f"버튼이 카드 오른쪽 위 모서리에 있지 않음: {cb} {bb}")
    btn.click(); p.wait_for_timeout(60)
    check(p.locator("#cycleConfirm").is_visible(), "사이클 초기화가 확인 없이 실행됨")
    p.click("#cycleNo"); p.wait_for_timeout(60)
    check(app.stored()["config"]["cycle"] == 4, "취소했는데 사이클이 바뀜")
    p.click("#cycleReset"); p.click("#cycleYes"); p.wait_for_timeout(80)
    c = app.stored()["config"]
    check(c["cycle"] == 1 and c["deloadAnchor"] == "2026-10-12" and c["deloadWeek"] is None, f"1사이클 1주차로 돌아가지 않음: {c}")
    check("1사이클 · 1주차" in app.week_text(), "주간 탭 표시가 1사이클 1주차가 아님")

def test_back_shoulder_sets_target(app):
    acc = [{"name": "바벨 로우", "group": "back", "sets": [{"w": 60, "r": 10}] * 3}]
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-06", {"bench": lift(85, 3, 2)}, acc)]))
    t = app.week_text()
    check("이번 주 3세트 · 1일 / 권장 주 6세트" in t, f"등 표시 문구가 다름: {t}")
    check("이틀에 나눠" not in t and "1–2회" not in t, "빼기로 한 문구가 남아 있음")
    w = p.locator("#p-week .meter", has_text="이번 주 3세트").locator(".fill").evaluate("e=>e.style.width")
    check(w == "50%", f"등 막대가 세트 기준(3/6)으로 차지 않음: {w}")
    check(p.locator("[data-warn='back']").count() == 0, "등을 1일 했는데 주의 표시가 뜸")

def pr_hist():
    return [sess("h1", "2026-09-28", {"squat": lift(120, 3, 1)}), sess("h2", "2026-10-03", {"squat": lift(120, 3, 2)})]  # 최고 140 (10/3)

def test_pr_popup_shows_for_new_best(app):
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 4); app.save()
    card = p.locator("#prCard")
    check(card.is_visible(), "최고 기록을 넘었는데 팝업이 뜨지 않음")
    t = card.inner_text()
    check("스쿼트, 한단계 위로!" in t and "지난 최고 140 kg (10/3)보다" in t, f"팝업 문구가 다름: {t}")
    check("오늘 탑세트" not in t and "추정 1RM ·" not in t, "빼기로 한 작은 글씨가 남아 있음")
    p.click("#prOk"); p.wait_for_timeout(400)
    check(p.locator("#prCard").count() == 0 and p.locator("#sumCard").is_visible(), "확인 후 요약 카드로 돌아가지 않음")

def test_pr_popup_conditions(app):
    # 최고 기록을 못 넘음
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 1); app.save()
    check(p.locator("#prCard").count() == 0, "최고 기록을 못 넘었는데 팝업이 뜸")
    # 볼륨 기록은 반복+여유가 8을 넘으면 추정치가 부정확하므로 띄우지 않음 (105×8 @4 → 147, 근력이면 140을 넘음)
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "volume"); app.log_top("squat", 8, 4); app.save()
    check(p.locator("#prCard").count() == 0, "볼륨 기록의 반복+여유가 8을 넘는데 팝업이 뜸")
    # 첫 기록은 비교 대상이 없으므로 띄우지 않음
    p = app.open("2026-10-07", state())
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 5); app.save()
    check(p.locator("#prCard").count() == 0, "첫 기록인데 팝업이 뜸")

def test_pr_popup_two_lifts_in_turn(app):
    hist = pr_hist() + [sess("h3", "2026-10-04", {"bench": lift(80, 3, 2)})]
    p = app.open("2026-10-07", state(sessions=hist))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.focus("squat"); app.log_top("squat", 4); app.focus("bench"); app.log_top("bench", 4); app.save()
    check("스쿼트, 한단계 위로!" in p.inner_text("#prCard"), "첫 팝업이 스쿼트가 아님")
    p.click("#prOk"); p.wait_for_timeout(400)
    check("벤치프레스, 한단계 위로!" in p.inner_text("#prCard"), "두 번째 팝업이 벤치프레스가 아님")
    p.click("#prOk"); p.wait_for_timeout(400)
    check(p.locator("#prCard").count() == 0, "팝업이 끝나지 않음")

def test_pr_popup_motion(app):
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 4)
    p.click("#saveSession"); p.wait_for_timeout(450)
    n = p.inner_text("#prCard .prhead span")
    check(n != "144 kg" and 140 <= float(n.split()[0]) < 144, f"무게가 지난 최고에서 올라가는 중이 아님: {n}")
    check(p.locator("#prWrap .fxbit").count() > 0, "꽃가루가 없음")
    check(float(p.eval_on_selector("#prCard", "e=>getComputedStyle(e).transform.split(',')[0].replace('matrix(','')")) != 1, "튀어 오르는 중이 아님")
    p.wait_for_timeout(1700)
    check(p.inner_text("#prCard .prhead span") == "144 kg", "무게가 새 기록에서 멈추지 않음")
    check(float(p.eval_on_selector("#prCard .prchip", "e=>getComputedStyle(e).opacity")) == 1, "▲ 칩이 나타나지 않음")
    check(p.locator("#prWrap .fxbit").count() == 0, "꽃가루가 남아 있음")

def test_pr_popup_reduced_motion(app):
    app.new_context(reduced_motion="reduce")
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 4)
    p.click("#saveSession"); p.wait_for_timeout(250)
    check(p.inner_text("#prCard .prhead span") == "144 kg" and p.locator(".fxbit").count() == 0, "동작 줄이기에서도 숫자·꽃가루가 움직임")

# ───────────────────────── v15 · 기록 보호 ─────────────────────────
def test_modal_escape_and_backdrop_cancel(app):
    p = app.open("2026-10-14", state(anchor="2026-09-28", cycle=4))
    app.tab("week")
    p.click("#cycleReset"); p.wait_for_timeout(60)
    check(p.locator("#modalWrap #cycleConfirm").is_visible(), "사이클 초기화 확인이 모달로 뜨지 않음")
    check(p.evaluate("document.activeElement.id") == "cycleNo", "처음 초점이 취소 버튼이 아님")
    p.keyboard.press("Escape"); p.wait_for_timeout(60)
    check(p.locator("#modalWrap").count() == 0 and app.stored()["config"]["cycle"] == 4, "Esc가 취소로 동작하지 않음")
    p.click("#cycleReset"); p.wait_for_timeout(60); p.mouse.click(5, 5); p.wait_for_timeout(60)
    check(p.locator("#modalWrap").count() == 0 and app.stored()["config"]["cycle"] == 4, "바깥 누름이 취소로 동작하지 않음")
    p.keyboard.press("Escape")   # 모달 없이 Esc → 오류 없음
    p.click("#cycleReset"); p.wait_for_timeout(60); p.click("#cycleYes"); p.wait_for_timeout(80)
    check(app.stored()["config"]["cycle"] == 1, "확인 후 초기화되지 않음")

def test_delete_and_reset_ask_first(app):
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}), sess("b", "2026-10-06", {"bench": lift(85, 3, 2)})]
    p = app.open("2026-10-07", state(sessions=ss))
    app.tab("log"); p.locator("#p-log details[data-key='log'] summary").click(); p.wait_for_timeout(60)
    p.click("[data-del='a']"); p.wait_for_timeout(60)
    check(p.locator("#delConfirm").is_visible() and "10/5 세션을 지울까요?" in p.inner_text("#delConfirm"), "세션 삭제가 확인 없이 실행됨")
    p.click("#delNo"); p.wait_for_timeout(60)
    check(len(app.stored()["sessions"]) == 2, "취소했는데 지워짐")
    p.click("[data-del='a']"); p.wait_for_timeout(60); p.click("#delYes"); p.wait_for_timeout(80)
    check([s["id"] for s in app.stored()["sessions"]] == ["b"], "확인 후 지워지지 않음")
    app.tab("set"); p.locator("#p-set details[data-key='data'] summary").click(); p.wait_for_timeout(60)
    p.click("#resetAll"); p.wait_for_timeout(60)
    check(p.locator("#resetConfirm").count() == 1 and "세션 1건" in p.inner_text("#resetConfirm"), "전체 초기화가 확인 없이 실행됨")
    p.click("#resetNo"); p.wait_for_timeout(60)
    check(app.stored()["sessions"][0]["id"] == "b", "취소했는데 초기화됨")
    p.click("#resetAll"); p.wait_for_timeout(60); p.click("#resetYes"); p.wait_for_timeout(80)
    check(all(s.get("example") for s in app.stored()["sessions"]), "확인 후 초기화되지 않음")

def test_clear_draft_asks_only_with_sets(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    app.tab("set"); p.locator("#p-set details[data-key='data'] summary").click(); p.wait_for_timeout(60)
    p.click("#clearDraft"); p.wait_for_timeout(60)
    check(p.locator("#draftConfirm").count() == 0 and app.stored()["draft"] is None, "기록한 세트가 없는데 물음")
    app.tab("today"); app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3)
    app.tab("set"); p.click("#clearDraft"); p.wait_for_timeout(60)
    check(p.locator("#draftConfirm").count() == 1 and "1세트" in p.inner_text("#draftConfirm"), "기록한 세트가 있는데 묻지 않음")
    p.click("#draftNo"); p.wait_for_timeout(60)
    check(app.stored()["draft"]["log"]["squat"]["reps"] == 3, "취소했는데 비워짐")
    p.click("#clearDraft"); p.wait_for_timeout(60); p.click("#draftYes"); p.wait_for_timeout(80)
    check(app.stored()["draft"] is None, "확인 후 비워지지 않음")

def test_save_warns_unapplied_top_set(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("bench", "strength"); app.focus("bench"); app.log_top("bench", 3)
    app.pick("squat", "strength"); app.focus("squat"); p.fill('[data-log="squat"][data-f="reps"]', "3")
    app.save()
    check(p.locator("#saveConfirm").count() == 1 and "스쿼트 탑세트" in p.inner_text("#saveConfirm"), "적었는데 확정 안 된 탑세트를 묻지 않음")
    p.click("#saveBack"); p.wait_for_timeout(60)
    check(len(app.stored()["sessions"]) == 0, "돌아가기인데 저장됨")
    app.save(); p.eval_on_selector("#saveAnyway", "b => { b.click(); b.click(); }"); p.wait_for_timeout(150)
    check(len(app.stored()["sessions"]) == 1, "그대로 저장을 두 번 누르면 두 번 저장됨")
    rec = app.stored()["sessions"][-1]["lifts"]
    check("bench" in rec and "squat" not in rec, f"그대로 저장 결과가 틀림: {rec}")

def test_save_warns_backoff_without_top(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_back("squat", 0, 3)
    app.save()
    check(p.locator("#saveConfirm").count() == 1 and "스쿼트 탑세트" in p.inner_text("#saveConfirm"), "백오프만 적고 탑세트 없는 종목을 묻지 않음")

def test_save_no_warn_for_untouched(app):
    hist = [sess("a", "2026-10-03", {}, [{"name": "바벨 로우", "group": "back", "sets": [{"w": 60, "r": 10}] * 3}])]
    p = app.open("2026-10-07", state(sessions=hist))
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.focus("bench"); app.log_top("bench", 3); app.save()
    check(p.locator("#saveConfirm").count() == 0 and p.locator("#sumCard").is_visible(), "손대지 않은 종목·미리 채운 보조운동 때문에 물음")
    check(list(app.stored()["sessions"][-1]["lifts"]) == ["bench"], "하지 않은 종목이 기록됨")

def test_save_warns_touched_acc_and_escapes_name(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("bench", "strength"); app.focus("bench"); app.log_top("bench", 3)
    app.focus("acc"); p.click("#accAdd"); p.wait_for_timeout(60)
    j = p.locator(".acc").count() - 1
    p.fill(f"[data-acc='{j}'][data-f='name']", '<b>x"'); p.dispatch_event(f"[data-acc='{j}'][data-f='name']", "change"); p.wait_for_timeout(60)
    app.save()
    check(p.locator("#saveConfirm").count() == 1, "손댄 보조운동에 ✓가 없는데 묻지 않음")
    t = p.inner_text("#saveConfirm")
    check('<b>x" — ✓ 없음' in t and p.locator("#saveConfirm li b").count() == 0, f"보조운동 확인 목록이 틀리거나 이름이 HTML로 해석됨: {t}")

def test_typed_top_reps_survive_switching_item(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.focus("squat"); p.fill('[data-log="squat"][data-f="reps"]', "3")
    app.focus("bench"); app.focus("squat")
    check(p.locator('[data-log="squat"][data-f="reps"]').input_value() == "3", "다른 항목을 펼쳤다 오면 적은 반복수가 사라짐")
    app.focus("bench"); app.log_top("bench", 3); app.save()
    check(p.locator("#saveConfirm").count() == 1 and "스쿼트 탑세트" in p.inner_text("#saveConfirm"), "접힌 카드에 적어 둔 탑세트를 묻지 않음")

def test_save_no_warn_after_switching_to_light(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    p.fill('[data-log="squat"][data-f="reps"]', "3"); p.dispatch_event('[data-log="squat"][data-f="reps"]', "input")
    app.pick("squat", "light"); app.focus("squat"); p.click('[data-lightdone="squat"]'); p.wait_for_timeout(60)
    app.save()
    check(p.locator("#saveConfirm").count() == 0, "경량으로 바꾼 종목에 탑세트 경고가 뜸")

# ───────────────────────── v15 · 첫 실행·추천 ─────────────────────────
def test_examples_not_in_tier_baseline(app):
    p = app.open("2026-10-07")            # 저장된 상태 없음 → 예시 6건(점수 평균 17.2)
    for k, v in zip(["sleepDur", "sleepQual", "soreness", "stress", "energy"], [4, 4, 4, 4, 3]):
        p.click(f'[data-q="{k}"][data-v="{v}"]')
    check(p.get_attribute(".tier", "data-t") == "neutral", "예시 기록이 피로도 기준선에 섞임(19점이 '양호'로 나옴)")

def test_readiness_wording(app):
    p = app.open("2026-10-07", state())
    t = p.inner_text("#p-today")
    check("근육 · 관절 컨디션" in t and "정신적 여유 (스트레스 적음)" in t, f"문항 문구가 바뀌지 않음: {t[:200]}")
    check(p.get_attribute('[data-q="sleepDur"][data-v="5"]', "title") == "7시간 이상", "수면 5번이 '7시간 이상'이 아님")

def test_first_run_setup_card(app):
    p = app.open("2026-10-07")                       # 새 사용자(예시 6건)
    card = p.locator("#rmSetup")
    check(card.is_visible() and card.bounding_box()["y"] < p.locator("[data-q]").first.bounding_box()["y"], "기준 무게 카드가 피로도 위에 없음")
    p.click('[data-rmhow="squat"][data-v="rm"]'); p.fill('[data-rmin="squat"][data-f="rm"]', "100")
    p.click('[data-rmhow="bench"][data-v="set"]'); p.fill('[data-rmin="bench"][data-f="w"]', "60"); p.fill('[data-rmin="bench"][data-f="r"]', "5")
    p.click("#rmSetupSave"); p.wait_for_timeout(60)
    check(p.locator("#rmSetup").is_visible(), "RIR을 고르지 않았는데 저장됨")
    p.select_option('[data-rmin="bench"][data-f="rir"]', "2")
    check("74" in p.inner_text('[data-rmest="bench"]'), "최근 세트 추정값(60×5 @2 → 74)이 안 보임")
    p.click('[data-rmhow="deadlift"][data-v="later"]'); p.click("#rmSetupSave"); p.wait_for_timeout(80)
    c = app.stored()["config"]
    check(c["oneRM"] == {"squat": 100, "bench": 74, "deadlift": 170} and c["rmKnown"] == {"squat": True, "bench": True, "deadlift": False} and c["rmSet"], f"저장 값이 틀림: {c}")
    ss = app.stored()["sessions"]
    check(len(ss) == 6 and all(s.get("example") for s in ss), "기준 무게만 정했는데 세션이 생김")
    check(p.locator("#rmSetup").count() == 0, "저장 후에도 카드가 남음")

def test_setup_all_later_closes_card(app):
    p = app.open("2026-10-07")
    for k in ["squat", "bench", "deadlift"]: p.click(f'[data-rmhow="{k}"][data-v="later"]')
    p.click("#rmSetupSave"); p.wait_for_timeout(60)
    c = app.stored()["config"]
    check(c["rmSet"] and not any(c["rmKnown"].values()) and p.locator("#rmSetup").count() == 0, f"모두 나중에 → 카드가 닫히지 않음: {c}")

def test_setup_card_migration(app):
    p = app.open("2026-10-07", state(rm_set=None))
    check(p.locator("#rmSetup").count() == 1, "새 사용자에게 카드가 없음")
    p = app.open("2026-10-07", state(rm_set=None, sessions=[sess("a", "2026-10-01", {"squat": lift(120, 3, 2)})]))
    check(p.locator("#rmSetup").count() == 0 and all(app.stored()["config"]["rmKnown"].values()), "기존 사용자(실제 세션)에게 카드가 뜸")
    p = app.open("2026-10-07", state(rm_set=None, rm={"squat": 150, "bench": 100, "deadlift": 170}))
    check(p.locator("#rmSetup").count() == 0, "1RM을 바꿔 둔 사용자에게 카드가 뜸")

def test_restore_old_backup_is_existing_user(app):
    p = app.open("2026-10-07")
    app.tab("set"); p.locator("#p-set details[data-key='data'] summary").click(); p.wait_for_timeout(60)
    bk = state(rm_set=None, sessions=[sess("r1", "2026-09-01", {"bench": lift(80, 5, 2)})])
    p.fill("#restoreIn", json.dumps({"config": bk["config"], "sessions": bk["sessions"]}))
    p.click("#restoreCheck"); p.wait_for_timeout(60); p.click("#restoreApply"); p.wait_for_timeout(100)
    app.tab("today")
    check(p.locator("#rmSetup").count() == 0 and app.stored()["config"]["rmSet"] is True, "예전 백업을 복원했는데 새 사용자 카드가 뜸")

def test_reset_all_returns_setup_card(app):
    p = app.open("2026-10-07", state())
    app.tab("set"); p.locator("#p-set details[data-key='data'] summary").click(); p.wait_for_timeout(60)
    p.click("#resetAll"); p.wait_for_timeout(60); p.click("#resetYes"); p.wait_for_timeout(80)
    app.tab("today")
    check(p.locator("#rmSetup").count() == 1 and app.stored()["config"]["rmSet"] is False, "전체 초기화 후 새 사용자 상태가 아님")

def test_unknown_lift_asks_inside_card(app):
    p = app.open("2026-10-07", state(known={"squat": True, "bench": True, "deadlift": False}))
    app.readiness(4); app.start_workout(); app.pick("deadlift", "light"); app.focus("deadlift")
    check(p.locator("[data-rmask='deadlift']").count() == 1 and p.locator("[data-lightdone='deadlift']").count() == 0, "기준 무게 없는 종목에 처방이 나옴")
    p.click('[data-rmhow="deadlift"][data-v="rm"]'); p.fill('[data-rmin="deadlift"][data-f="rm"]', "180")
    p.click("[data-rmsave='deadlift']"); p.wait_for_timeout(80)
    c = app.stored()["config"]
    check(c["oneRM"]["deadlift"] == 180 and c["rmKnown"]["deadlift"] and p.locator("[data-lightdone='deadlift']").count() == 1, f"카드 안 입력 후 처방이 나오지 않음: {c}")

def test_settings_rm_marks_known_and_week_skips_unknown(app):
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}), sess("b", "2026-10-06", {"squat": lift(120, 3, 2)})]
    p = app.open("2026-10-07", state(sessions=ss, known={"squat": True, "bench": False, "deadlift": True}))
    app.tab("week")
    check(p.locator("[data-warn='bench']").count() == 0 and p.locator("[data-warn='deadlift']").count() == 1, "기준 무게 없는 종목에 주간 '!'가 붙음")
    app.tab("set"); p.fill('[data-rm="bench"]', "90"); p.dispatch_event('[data-rm="bench"]', "change"); p.wait_for_timeout(80)
    check(app.stored()["config"]["rmKnown"]["bench"] is True, "설정 탭에서 1RM을 넣었는데 rmKnown이 거짓")

def picks(p):
    return {k: next((m for m in ["strength", "volume", "light"] if p.locator(f'[data-pick="{k}"][data-m="{m}"][aria-pressed="true"]').count()), None)
            for k in ["squat", "bench", "deadlift"]}

def test_recommend_skips_yesterday_lower(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-06", {"squat": lift(120, 3, 2)})]))
    app.readiness(4); app.start_workout()
    check(picks(p) == {"squat": None, "bench": "strength", "deadlift": None}, f"어제 스쿼트인데 추천이 틀림: {picks(p)}")

def test_recommend_deficit_and_volume(app):
    sq = dict(lift(120, 3, 2, back=[3, 3, 3, 3]), backPct=80)            # 이번 주 스쿼트 ≥80% 5세트(하한 4 채움)
    p = app.open("2026-10-09", state(sessions=[sess("a", "2026-10-06", {"squat": sq})]))
    app.readiness(4); app.start_workout()
    check(picks(p) == {"squat": None, "bench": "strength", "deadlift": "strength"}, f"부족분 기준 추천이 틀림: {picks(p)}")
    bn = dict(lift(85, 3, 2, back=[3, 3, 3, 3]), backPct=80)             # 벤치 5세트 = 하한 5 → 볼륨
    p = app.open("2026-10-09", state(sessions=[sess("b", "2026-10-07", {"bench": bn})]))
    app.readiness(4); app.start_workout()
    check(picks(p)["bench"] == "volume", f"하한을 채운 종목이 볼륨이 아님: {picks(p)}")

def test_recommend_monday_after_sunday_and_unknown(app):
    p = app.open("2026-10-12", state(sessions=[sess("a", "2026-10-11", {"deadlift": lift(150, 3, 2)})],
                                     known={"squat": True, "bench": False, "deadlift": True}))
    app.readiness(4); app.start_workout()
    check(picks(p) == {"squat": None, "bench": None, "deadlift": None}, f"월요일·기준 무게 없는 종목 처리 틀림: {picks(p)}")

def test_recommend_keeps_user_choice(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout()
    app.pick("bench", "")
    app.reload()
    check(picks(p)["bench"] is None and picks(p)["squat"] == "strength", f"사용자가 바꾼 선택이 덮어써짐: {picks(p)}")

def test_recommend_skips_lift_saved_today(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-07", {"squat": lift(120, 3, 2)})]))
    app.readiness(4); app.start_workout()
    check(picks(p) == {"squat": None, "bench": "strength", "deadlift": None}, f"오늘 이미 스쿼트를 저장했는데 하체를 또 추천: {picks(p)}")

def test_setup_set_below_bar_rejected(app):
    p = app.open("2026-10-07")
    p.click('[data-rmhow="squat"][data-v="set"]'); p.fill('[data-rmin="squat"][data-f="w"]', "5"); p.fill('[data-rmin="squat"][data-f="r"]', "5")
    p.select_option('[data-rmin="squat"][data-f="rir"]', "2"); p.click("#rmSetupSave"); p.wait_for_timeout(60)
    check(p.locator("#rmSetup").is_visible() and "20" in p.inner_text("#toast"), "빈 봉보다 가벼운 추정 1RM이 저장됨")

# ───────────────────────── v15 · 처방 보정 ─────────────────────────
def answer(p, vals):
    for k, v in zip(["sleepDur", "sleepQual", "soreness", "stress", "energy"], vals):
        p.click(f'[data-q="{k}"][data-v="{v}"]')

def tier_at(app, st, vals):
    p = app.open("2026-10-07", st); answer(p, vals)
    return p.get_attribute(".tier", "data-t")

def test_tier_absolute_thresholds(app):
    # 양호 ≥20 · 보통 14–19 · 주의 10–13 · 경고 ≤9 (근육 1점 규칙을 피하려고 soreness ≥2)
    cases = [([4,4,4,4,4], "green"), ([4,4,4,4,3], "neutral"), ([3,3,3,3,2], "neutral"),
             ([3,3,3,2,2], "amber"), ([2,2,2,2,2], "amber"), ([2,2,2,2,1], "red")]
    for vals, want in cases:
        got = tier_at(app, state(), vals)
        check(got == want, f"{sum(vals)}점 등급이 {want}가 아님: {got}")

def test_tier_personal_baseline_sd_floor_3(app):
    hist = [sess(f"b{i}", f"2026-09-{21+i:02d}", {}, score=15) for i in range(6)]   # 평균 15, SD 0 → 하한 3
    cases = [([4,3,3,3,4], "green"), ([3,3,3,3,2], "neutral"), ([3,3,3,2,2], "amber"),
             ([3,2,2,2,2], "amber"), ([2,2,2,2,2], "red")]   # 17 · 14 · 13 · 11 · 10
    for vals, want in cases:
        got = tier_at(app, state(sessions=hist), vals)
        check(got == want, f"기준선 15점에서 {sum(vals)}점 등급이 {want}가 아님: {got}")

def test_rir_starts_unselected_and_is_required(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    sel = '[data-log="squat"][data-f="rir"]'
    check(p.input_value(sel) == "", "RIR이 '선택'이 아니라 값이 골라진 채 시작함")
    labels = p.eval_on_selector(sel, "s => [...s.options].map(o => o.textContent)")
    check(labels == ["선택", "0회 · 더는 못 함", "1회", "2회", "3회", "4회", "5회 이상"], f"RIR 선택지가 다름: {labels}")
    p.fill('[data-log="squat"][data-f="reps"]', "3"); p.click('[data-apply="squat"]'); p.wait_for_timeout(60)
    check("남은 여유를 고르세요" in p.inner_text("#toast"), "RIR을 안 골랐는데 안내가 없음")
    check(p.evaluate("document.activeElement.getAttribute('data-f')") == "rir", "RIR 드롭다운에 초점이 가지 않음")
    check(p.locator('[data-apply="squat"]').count() == 1 and "추정 1RM" not in p.inner_text(".rx"), "RIR 없이 탑세트가 확정됨")

def test_rir_choice_survives_switching_item(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.focus("squat"); p.select_option('[data-log="squat"][data-f="rir"]', "1")
    app.focus("bench"); app.focus("squat")
    check(p.input_value('[data-log="squat"][data-f="rir"]') == "1", "다른 항목을 펼쳤다 오면 고른 RIR이 사라짐")

def test_low_rir_lowers_base_rm(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    w = float(p.inner_text(".rx .kg b"))
    app.log_top("squat", 3, 0); app.save()           # 목표 반복은 채웠지만 여유 0 → 목표보다 2회 이상 부족
    st = app.stored(); rec = st["sessions"][-1]["lifts"]["squat"]
    check(st["config"]["oneRM"]["squat"] < 140, f"여유가 목표보다 적은데 기준 1RM이 내려가지 않음: {st['config']['oneRM']}")
    check(rec["weight"] == w and rec["reps"] == 3 and rec["rir"] == 0 and rec["e1rm"] == round(w * (1 + 3/30) * 10) / 10,
          f"저장된 기록 값이 입력과 다름: {rec}")
    check(rec.get("sfx") == 2 and rec["surplus"] < 0, f"새 식 표시·surplus가 틀림: {rec}")
    app.reload()
    check(app.stored()["sessions"][-1]["lifts"]["squat"].get("sfx") == 2, "다시 불러오면 sfx가 사라짐")

def test_edit_old_record_keeps_old_surplus(app):
    old = lift(120, 3, 2); old.update({"tgtReps": 3, "tgtRir": 2})     # sfx 없음 = 예전 식
    new = dict(old, sfx=2)
    p = app.open("2026-10-07", state(sessions=[sess("o", "2026-10-05", {"squat": old}), sess("n", "2026-10-06", {"bench": dict(new)})]))
    app.tab("log")
    p.locator("#p-log details[data-key='log'] summary").click(); p.wait_for_timeout(60)
    for sid, k in (("o", "squat"), ("n", "bench")):
        p.click(f'[data-edit="{sid}"]'); p.wait_for_timeout(60)
        p.select_option(f'[data-ef="rir"][data-lift="{k}"]', "0"); p.click(f'[data-esave="{sid}"]'); p.wait_for_timeout(80)
    ss = {s["id"]: s for s in app.stored()["sessions"]}
    check(ss["o"]["lifts"]["squat"]["surplus"] == 0, f"예전 기록이 새 식으로 다시 계산됨: {ss['o']['lifts']['squat']}")
    check(ss["n"]["lifts"]["bench"]["surplus"] == -2, f"새 기록이 새 식으로 다시 계산되지 않음: {ss['n']['lifts']['bench']}")

def test_week_shows_volume_sets_and_message(app):
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)
    ss = [sess("a", "2026-10-05", {"squat": vol}), sess("b", "2026-10-06", {"bench": lift(85, 3, 2, back=[3, 3])})]
    p = app.open("2026-10-07", state(sessions=ss))
    t = app.week_text()
    check("0 / 목표 4–6세트 · 볼륨 3" in t, f"스쿼트 볼륨 세트 표시가 없음: {t}")
    check("· 볼륨" not in p.inner_text("#p-week .meter:has-text('벤치프레스')"), "볼륨 세트가 없는 종목에 볼륨 표시가 붙음")
    p.click("[data-warn='squat']"); p.wait_for_timeout(60)
    check("근력 세트가 목표(4세트)보다 적습니다. 볼륨 3세트는 따로 셉니다." in p.inner_text("#p-week"), "볼륨이 있는 종목의 '!' 문구가 다름")

def test_volume_sets_exclude_heavy_counted(app):
    # 예전 볼륨 기록: 탑세트 80%(≥80%로 셈) + 백오프 75% 2세트 → ≥80% 1 · 볼륨 2 (합 3 = 실제 세트 수)
    old = {"weight": 112.5, "reps": 5, "rir": 2, "mode": "volume", "pct": 80, "backReps": [5, 5], "e1rm": 140}
    ss = [sess("a", "2026-10-05", {"squat": old}), sess("b", "2026-10-06", {})]
    app.open("2026-10-07", state(sessions=ss))
    t = app.week_text()
    check("1 / 목표 4–6세트 · 볼륨 2" in t, f"≥80%로 센 세트를 볼륨 세트로 또 세거나 빠뜨림: {t}")

def test_log_bars_show_volume_sets(app):
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": vol})]))
    app.tab("log")
    check(p.locator(".wbars .volbar").count() == 1, "주별 막대에 볼륨 세트 막대가 없음")
    legend = p.locator(".card", has_text="주별 ≥80% 세트").locator(".legend").inner_text()
    check("볼륨 세트" in legend and "디로드 주" in legend, f"범례에 '볼륨 세트'가 없거나 기존 항목이 빠짐: {legend}")

def warn_state():
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}), sess("b", "2026-10-06", {"bench": lift(85, 3, 2)})]
    return state(sessions=ss)   # 벤치·데드가 하한 미달, 등·어깨 없음 → '!' 여럿

def test_warn_popover_opens_on_tap_only(app):
    p = app.open("2026-10-07", warn_state()); app.tab("week")
    pop = p.locator("#warnPop")
    check(pop.count() == 0 or not pop.is_visible(), "'!'를 누르기 전에 말풍선이 보임")
    p.click("[data-warn='bench']"); p.wait_for_timeout(60)
    check(pop.is_visible() and "벤치프레스" in pop.inner_text(), "'!'를 눌러도 말풍선이 안 뜸")
    p.click("[data-warn='deadlift']"); p.wait_for_timeout(60)
    check(p.locator("#warnPop:visible").count() == 1 and "데드리프트" in pop.inner_text(), "말풍선이 하나만 열리지 않음")
    p.click("[data-warn='deadlift']"); p.wait_for_timeout(60)
    check(not pop.is_visible(), "같은 '!'를 다시 눌러도 닫히지 않음")
    p.click("[data-warn='bench']"); p.mouse.click(5, 5); p.wait_for_timeout(60)
    check(not pop.is_visible(), "바깥을 눌러도 닫히지 않음")
    p.click("[data-warn='bench']"); p.keyboard.press("Escape"); p.wait_for_timeout(60)
    check(not pop.is_visible(), "Esc로 닫히지 않음")

def test_warn_popover_fits_phone(app):
    app.new_context(viewport={"width": 390, "height": 844})
    p = app.open("2026-10-07", warn_state()); app.tab("week")
    for k in ("week", "bench", "deadlift", "shoulder"):
        b = p.locator(f"[data-warn='{k}']")
        if not b.count(): continue
        b.click(); p.wait_for_timeout(60)
        box = p.locator("#warnPop").bounding_box()
        check(box["x"] >= 0 and box["x"] + box["width"] <= 390, f"'{k}' 말풍선이 화면 밖으로 나감: {box}")
        b.click(); p.wait_for_timeout(40)

def test_warn_popover_closes_on_touch_outside(app):
    # iPhone Safari는 버튼이 아닌 곳을 눌러도 click을 보내지 않음 → 누르기 시작(pointerdown)만으로 닫혀야 함
    p = app.open("2026-10-07", warn_state()); app.tab("week")
    p.click("[data-warn='bench']"); p.wait_for_timeout(60)
    p.dispatch_event("#p-week .meter .track >> nth=0", "pointerdown", {"bubbles": True})
    p.wait_for_timeout(60)
    check(not p.locator("#warnPop").is_visible(), "click 없이 바깥을 누르면 말풍선이 닫히지 않음")

def test_high_target_rir_shortfall_does_not_lower_rm(app):
    # 경고 날 근력 80% × 3 → 목표 여유 5. 4회 남았다고 적어도 기준 1RM은 내려가지 않음(하향 보정은 목표 여유 3회 이하일 때만)
    p = app.open("2026-10-07", state())
    app.readiness(1); app.start_workout(); app.pick("squat", "strength")
    check("(5RIR)" in p.inner_text(".rx .setmeta"), f"전제: 목표 여유가 5가 아님: {p.inner_text('.rx .setmeta')}")
    app.log_top("squat", 3, 4); app.save()
    check(app.stored()["config"]["oneRM"]["squat"] == 140, f"목표 여유 5에서 4회 남김으로 기준 1RM이 내려감: {app.stored()['config']['oneRM']}")

def test_shortfall_notice_does_not_ask_manual_rm_change(app):
    # 기준 1RM은 기록마다 이미 자동으로 내려가므로, 안내가 손으로 또 내리라고 하면 두 번 깎게 됨
    short = dict(lift(120, 3, 1), surplus=-1, tgtReps=3, tgtRir=2, sfx=2)
    ss = [sess(f"s{i}", d, {"squat": dict(short)}) for i, d in enumerate(["2026-09-28", "2026-10-01", "2026-10-05"])]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("log")
    t = p.inner_text("#p-log")
    check("모자랐습니다" in t, f"전제: 부족 안내가 없음: {t[:300]}")
    check("설정에서 기준 1RM을 조정하세요" not in t, "부족 안내가 기준 1RM을 손으로 조정하라고 함")

# ───────────────────────── v15 · 기록 탭 ─────────────────────────
def trend_state():
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)                     # 8+3 > 8 → 추이에서 뺌 (e1 143.5)
    light = {"weight": 85, "reps": 5, "rir": 4, "setsDone": 3, "heavySets": 0, "mode": "light", "pct": 60, "e1rm": None}
    dvol = lift(120, 6, 3, mode="volume", pct=70)                                  # 데드는 볼륨만
    return state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}),       # e1 140
                           sess("b", "2026-10-06", {"squat": lift(122.5, 3, 2)}),     # e1 142.9
                           sess("c", "2026-10-07", {"squat": vol, "deadlift": dvol}),
                           sess("d", "2026-10-07", {"squat": light})])

def test_trend_uses_low_rep_records_only(app):
    p = app.open("2026-10-08", trend_state()); app.tab("log")
    sq = json.loads(p.locator(".spark", has_text="스쿼트").first.get_attribute("data-pts"))
    check([x["v"] for x in sq] == [140, 142.9], f"추이에 볼륨·경량 기록이 섞임: {sq}")
    v = p.inner_text("#e1Verdict")
    check("스쿼트 +2.9kg" in v and "데드 볼륨만" in v and "벤치 기록 없음" in v, f"판정 문구가 다름: {v}")
    check("볼륨 기록은 추이에서 뺍니다 (추정 오차가 큼)" in p.locator(".spark", has_text="데드리프트").inner_text(), "볼륨만 있는 종목 안내가 없음")
    check("볼륨 기록은" not in p.locator(".spark", has_text="벤치프레스").inner_text(), "기록이 없는 종목에 볼륨 안내가 붙음")
    check("볼륨은 반복+여유 8 이하만" in p.locator(".card", has_text="추정 1RM 추이").locator(".legend").inner_text(), "범례에 규칙이 없음")

def test_trend_keeps_strength_overshoot(app):
    # 근력 모드는 반복+여유가 8을 넘어도 추이에 넣음 (110×7 @3 → e1 146.7)
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}), sess("b", "2026-10-06", {"squat": lift(110, 7, 3)})]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("log")
    sq = json.loads(p.locator(".spark", has_text="스쿼트").first.get_attribute("data-pts"))
    check([x["v"] for x in sq] == [140, 146.7], f"근력 기록이 반복+여유 때문에 빠짐: {sq}")

def test_stall_ignores_high_rep_best(app):
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)                     # 오래전 볼륨 e1 143.5
    ss = [sess("v", "2026-09-01", {"squat": vol})] + [
          sess(f"s{i}", d, {"squat": lift(w, 3, 2)}) for i, (d, w) in enumerate(
              [("2026-09-08", 117.5), ("2026-09-15", 118.5), ("2026-09-22", 120), ("2026-09-29", 121)])]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("log")
    check("넘지 못했습니다" not in p.inner_text("#p-log"), "볼륨 기록의 추정치 때문에 정체 경고가 뜸")

def test_summary_e1_ignores_high_rep(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 2)})]))
    app.readiness(4); app.start_workout(); app.pick("squat", "volume"); app.log_top("squat", 8); app.save()   # 8회 + 여유 2 > 8
    check("추정 1RM" not in p.inner_text("#sumCard"), "반복+여유 > 8인 볼륨 기록으로 요약에 추정 1RM 변화가 나옴")

def test_pr_compares_with_trend_best(app):
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)                     # e1 143.5 — 비교에서 뺌
    ss = [sess("v", "2026-10-01", {"squat": vol}), sess("s", "2026-10-05", {"squat": lift(117.5, 3, 2)})]   # e1 137.1
    p = app.open("2026-10-07", state(sessions=ss))
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3, 2); app.save()   # 120×3@2 = 140
    check(p.locator("#prCard").count() == 1 and "지난 최고 137.1 kg" in p.inner_text("#prCard"),
          "최고 기록 비교에 볼륨 기록의 추정치가 섞임")

def test_pr_strength_overshoot_counts(app):
    # 근력 모드는 반복+여유가 8을 넘어도 오늘 기록을 판정함 (120×7 @2 → e1 156)
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 7, 2); app.save()
    check(p.locator("#prCard").count() == 1, "근력 모드인데 반복+여유가 8을 넘었다고 최고 기록 카드가 안 뜸")

def test_spark_shows_first_value(app):
    p = app.open("2026-10-08", trend_state()); app.tab("log")
    texts = p.locator(".spark", has_text="스쿼트").first.locator("svg text").all_text_contents()
    check("140" in texts and "142.9" in texts, f"추이 그래프에 첫 값·마지막 값이 함께 없음: {texts}")

def test_lift_history_list(app):
    p = app.open("2026-10-08", trend_state()); app.tab("log")
    d = p.locator('details.hist[data-key="hist-squat"]')
    check("기록 4회" in d.locator("summary").inner_text(), "기록 수가 경량·볼륨을 포함하지 않음")
    d.locator("summary").click(); p.wait_for_timeout(60)
    rows = d.locator(".hrow").all_inner_texts()
    check(len(rows) == 4 and "10/07 (수)" in rows[0], f"최근 기록이 위에 오지 않음: {rows}")
    check(any("경량" in r and "85×5 ×3" in r and "–" in r for r in rows), f"경량 행이 다름: {rows}")
    check(any("볼륨" in r and "105×8 @3 · 8·8" in r and "–" in r for r in rows), f"볼륨 행이 다름: {rows}")
    check(any("근력" in r and "122.5×3 @2" in r and "142.9" in r for r in rows), f"근력 행이 다름: {rows}")
    p.click('[data-cal="-1"]'); p.wait_for_timeout(60)
    check(p.locator('details.hist[data-key="hist-squat"]').evaluate("e => e.open"), "다시 그리면 목록이 접힘")

def test_lift_history_caps_rows(app):
    ss = [sess(f"s{i}", f"2026-09-{10+i:02d}", {"squat": lift(100 + i, 3, 2)}) for i in range(12)]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("log")
    d = p.locator('details.hist[data-key="hist-squat"]'); d.locator("summary").click(); p.wait_for_timeout(60)
    rows = d.locator(".hrow").all_inner_texts()
    check(len(rows) == 11 and "… 2회 더" in rows[-1], f"목록이 최근 10개 + '… n회 더'가 아님: {len(rows)} {rows[-1:]}")

def test_total3_uses_best_e1rm(app):
    ss = [sess("a", "2026-10-01", {"squat": lift(120, 3, 2)}),                                       # 140
          sess("b", "2026-10-05", {"squat": lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)}),   # 143.5 — 뺌
          sess("c", "2026-10-06", {"bench": lift(85, 3, 2)})]                                          # 99.2
    p = app.open("2026-10-07", state(sessions=ss, rm={"squat": 100, "bench": 90, "deadlift": 170})); app.tab("log")
    card = p.locator(".card", has=p.locator(".total3"))
    check("종목별 최고 추정 1RM의 합입니다." in card.inner_text(), "3대 합 부제가 다름")
    check(card.locator(".sum b").inner_text() == "239.2", f"3대 합이 최고 추정 1RM 합이 아님: {card.locator('.sum b').inner_text()}")
    ones = [t.replace("\n", " ") for t in card.locator(".one").all_inner_texts()]
    check(ones == ["140 스쿼트 10/1", "99.2 벤치 10/6", "– 데드"], f"종목별 값·날짜가 다름: {ones}")
    p = app.open("2026-10-07", state(sessions=[])); app.tab("log")
    check(p.locator(".total3 .sum b").inner_text() == "–", "기록이 없는데 3대 합에 숫자가 나옴")

def test_total3_ignores_examples(app):
    p = app.open("2026-10-07"); app.tab("log")       # 새 사용자(예시 6건)
    check("예시 포함" in p.inner_text("#p-log"), "예시 기록이 없어 확인할 수 없음")
    card = p.locator(".card", has=p.locator(".total3"))
    ones = [t.replace("\n", " ") for t in card.locator(".one").all_inner_texts()]
    check(card.locator(".sum b").inner_text() == "–" and ones == ["– 스쿼트", "– 벤치", "– 데드"], f"첫 저장 전 3대 합에 예시 값이 나옴: {card.inner_text()}")

def test_spark_head_has_no_conflicting_count(app):
    # 추이 점이 2개 미만이어도 기록이 있으면 머리말에 '기록 0회'를 따로 적지 않음 (아래 목록의 '기록 n회'와 엇갈림)
    p = app.open("2026-10-08", trend_state()); app.tab("log")
    head = p.locator(".spark", has_text="데드리프트").locator(".spark-head").inner_text()
    check("기록" not in head, f"머리말 기록 수가 목록과 엇갈림: {head}")
    check("기록 0회" in p.locator(".spark", has_text="벤치프레스").locator(".spark-head").inner_text(), "기록이 없는 종목의 머리말이 바뀜")

# ───────────────────────── 화면의 작은 문제 ─────────────────────────
def test_summary_third_tile_high_rep_volume_only(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "volume"); app.log_top("squat", 8); app.log_back("squat", 0, 8); app.save()
    t = [x.replace("\n", " ") for x in p.locator("#sumCard .tile").all_inner_texts()]
    check(t[-1] == "2 볼륨 세트", f"고반복 볼륨만 한 날의 셋째 칸이 볼륨 세트가 아님: {t}")

def test_session_edit_rir_labels_match_today(app):
    app.new_context(viewport={"width": 390, "height": 844})
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 0)})]))
    app.tab("log"); p.locator("#p-log details[data-key='log'] summary").click(); p.wait_for_timeout(60)
    p.click("[data-edit='a']"); p.wait_for_timeout(60)
    opts = p.locator('[data-ef="rir"][data-lift="squat"] option').all_inner_texts()
    check(opts == ["0회 · 더는 못 함", "1회", "2회", "3회", "4회", "5회 이상"], f"세션 수정의 남은 여유 문구가 오늘 탭과 다름: {opts}")
    check(p.locator('[data-ef="rir"][data-lift="squat"]').input_value() == "0", "저장된 여유가 골라져 있지 않음")
    w = p.locator('[data-ef="rir"][data-lift="squat"]').evaluate("e => { var a = e.offsetWidth; e.style.width = 'max-content'; return [a, e.offsetWidth]; }")
    check(w[0] >= w[1], f"휴대폰 폭에서 남은 여유 문구가 잘림: {w}")

def test_setup_all_later_shows_no_saved_toast(app):
    p = app.open("2026-10-07")
    for k in ["squat", "bench", "deadlift"]: p.click(f'[data-rmhow="{k}"][data-v="later"]')
    p.click("#rmSetupSave"); p.wait_for_timeout(60)
    check("저장했습니다" not in p.locator("#toast").text_content(), "모두 나중에인데 저장했다고 알림")
    p = app.open("2026-10-07", state(rm_set=False))
    p.click('[data-rmhow="squat"][data-v="rm"]'); p.fill('[data-rmin="squat"][data-f="rm"]', "100"); p.click("#rmSetupSave"); p.wait_for_timeout(60)
    check("기준 무게를 저장했습니다" in p.locator("#toast").text_content(), "기준 무게를 넣었는데 저장 알림이 없음")

def test_progress_excludes_lift_waiting_for_rm(app):
    p = app.open("2026-10-07", state(known={"squat": True, "bench": True, "deadlift": False}))
    app.readiness(4); app.start_workout(); app.pick("bench", "strength")
    before = p.inner_text("#progress .ph b")
    app.pick("deadlift", "strength")
    check(p.inner_text("#progress .ph b") == before, f"기준 무게를 안 정한 종목이 진행 막대에 잡힘: {before} → {p.inner_text('#progress .ph b')}")
    app.focus("bench")
    check("대기" in p.inner_text('[data-focus="deadlift"]'), "기준 무게를 기다리는 종목이 끝난 것으로 보임")

def test_save_with_nothing_confirmed_says_so_at_once(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.focus("squat"); p.fill('[data-log="squat"][data-f="reps"]', "3")
    app.save()
    t = p.inner_text("#saveConfirm")
    check("기록할 세트가 없습니다" in t and "스쿼트 탑세트" in t, f"저장할 것이 없다는 안내가 바로 나오지 않음: {t}")
    check(p.locator("#saveAnyway").count() == 0, "저장할 것이 없는데 [그대로 저장]이 있음")
    w = p.eval_on_selector("#saveBack", "b => [b.offsetWidth, b.parentNode.offsetWidth]")
    check(w[0] == w[1], f"버튼이 하나뿐인데 폭을 다 채우지 않음: {w}")
    p.click("#saveBack"); p.wait_for_timeout(60)
    check(p.locator("#modalWrap").count() == 0 and len(app.stored()["sessions"]) == 0, "돌아가기로 닫히지 않음")

def test_reset_and_restore_clear_rm_inputs(app):
    for how in ["reset", "restore"]:
        p = app.open("2026-10-07", state(rm_set=False))
        p.click('[data-rmhow="squat"][data-v="rm"]'); p.fill('[data-rmin="squat"][data-f="rm"]', "123")
        app.tab("set"); p.locator("#p-set details[data-key='data'] summary").click(); p.wait_for_timeout(60)
        if how == "reset":
            p.click("#resetAll"); p.wait_for_timeout(60); p.click("#resetYes")
        else:
            bk = state(rm_set=False)
            p.fill("#restoreIn", json.dumps({"config": bk["config"], "sessions": []}))
            p.click("#restoreCheck"); p.wait_for_timeout(60); p.click("#restoreApply")
        p.wait_for_timeout(100); app.tab("today")
        check(p.locator("#rmSetup").count() == 1, f"{how}: 기준 무게 카드가 없음")
        check(p.locator('[data-rmhow][aria-pressed="true"]').count() == 0 and p.locator("[data-rmin]").count() == 0, f"{how}: 예전에 적던 값이 남음")

def test_history_row_fits_phone(app):
    app.new_context(viewport={"width": 390, "height": 844})
    ss = [sess("a", "2026-10-05", {"deadlift": lift(182.5, 10, 5, back=[10, 10, 10, 10])})]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("log")
    d = p.locator('details.hist[data-key="hist-deadlift"]'); d.locator("summary").click(); p.wait_for_timeout(60)
    w = d.locator(".hrow").evaluate("e => [e.scrollWidth, e.clientWidth]")
    check(w[0] <= w[1], f"긴 기록 줄이 넘침: {w}")
    check("10·10·10·10" in d.locator(".hrow").inner_text(), "세트 글이 잘림")

# ───────────────────────── 화면 개편 · 폰트 ─────────────────────────
FONTS = pathlib.Path(__file__).resolve().parent.parent / "site" / "fonts"

def test_font_loads_and_covers_app_text(app):
    p = app.open("2026-10-07", state())
    r = p.evaluate("""async () => {
      const fs = await Promise.all(["400","700"].map(w => document.fonts.load(w + " 20px LevelUp", "가")));
      const cv = document.createElement("canvas").getContext("2d"), miss = [];
      const text = [...new Set(document.documentElement.innerHTML)].filter(c => c > " ");
      for (const c of text) {          // 폰트에 없으면 대체 글꼴(폭이 다른 두 글꼴)에 따라 폭이 달라짐
        const w = f => { cv.font = "40px LevelUp, " + f; return cv.measureText(c).width; };
        if (w("monospace") !== w("serif") && w("monospace") !== w("sans-serif")) miss.push(c);
      }
      return [fs.map(f => f.length), miss];
    }""")
    check(r[0] == [1, 1], f"레벨업 폰트를 불러오지 못함: {r[0]}")
    check(r[1] == [], f"폰트에 없는 글자: {r[1]}")

def test_font_files_small(app):
    size = sum(f.stat().st_size for f in FONTS.glob("*.woff2"))
    check(0 < size <= 500 * 1024 and (FONTS / "OFL.txt").exists(), f"폰트 용량·라이선스 확인: {size}")

def run_split(names, jobs):
    """테스트끼리는 브라우저 문맥이 따로라 서로 영향이 없음 → 묶음마다 이 파일을 따로 실행"""
    procs = [subprocess.Popen([sys.executable, __file__, "-only", ",".join(names[i::jobs])], stdout=subprocess.PIPE, text=True) for i in range(jobs)]
    outs = [q.communicate()[0] for q in procs]
    lines = [l for o in outs for l in o.splitlines() if l.startswith(("PASS", "FAIL"))]
    for l in sorted(lines, reverse=True): print(l)
    ok = sum(l.startswith("PASS") for l in lines)
    print(f"\n{ok}/{len(names)} passed")
    sys.exit(0 if ok == len(names) and not any(q.returncode for q in procs) else 1)

def main():
    names, args, jobs = [n for n in globals() if n.startswith("test_")], sys.argv[1:], 5
    if args[:1] == ["-only"]: names, jobs = args[1].split(","), 1
    else:
        if args[:1] == ["-j"]: jobs, args = int(args[1]), args[2:]
        if args: names = [n for n in names if any(a in n for a in args)]
        jobs = min(jobs, len(names))
        if jobs > 1: run_split(names, jobs)
    failed = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for n in names:
            app = App(browser)
            try:
                globals()[n](app)
                if app.errors: raise AssertionError("페이지 오류: " + "; ".join(app.errors))
                print("PASS ", n)
            except Exception as e:
                failed += 1
                msg = str(e) if isinstance(e, AssertionError) else traceback.format_exc(limit=1)
                print("FAIL ", n, "—", msg.strip().splitlines()[-1][:220])
            finally:
                app.ctx.close()
        browser.close()
    print(f"\n{len(names)-failed}/{len(names)} passed")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
