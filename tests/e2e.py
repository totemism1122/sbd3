"""오늘의 3대 처방 — 회귀 테스트 (Playwright)

실행: python3 tests/e2e.py            # 전체
      python3 tests/e2e.py acc        # 이름에 'acc'가 들어간 테스트만
      python3 tests/e2e.py -j 1       # 나누지 않고 하나씩 (기본은 다섯 묶음을 동시에)
      RX_APP=site/index.html python3 tests/e2e.py   # 사이트 빌드 결과물 검증
각 테스트는 localStorage에 상태를 직접 주입하고 시계를 고정해 결정적으로 동작한다.
"""
import json, os, pathlib, subprocess, sys, time, traceback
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
        self.acted = 0
        self.new_context(viewport={"width": width, "height": 950}, timezone_id=tz)

    def new_context(self, **opts):
        """브라우저 문맥을 (다시) 만든다. 기본은 '동작 줄이기'라 화면이 바로 바뀐다 — 움직임까지 보는 테스트는 app.motion()."""
        opts.setdefault("reduced_motion", "reduce")
        if self.ctx: self.ctx.close()
        opts.setdefault("viewport", {"width": 820, "height": 950})
        self.ctx = self.browser.new_context(**opts)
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

    def motion(self, **opts):
        self.new_context(reduced_motion="no-preference", **opts)

    def settle(self):
        """화면 넘김이 끝날 때까지"""
        self.page.wait_for_timeout(20)
        self.page.wait_for_function("""() => !document.querySelector('.ghost,.result') &&
            !document.getAnimations().some(a => a.playState === 'running' && a.effect.target && a.effect.target.closest('#app'))""")

    def _press(self, sel):
        """눌러서 화면이 자리 잡을 때까지. 앱이 '두 번 누르기'로 보는 간격(300ms) 안이면 그만큼 기다렸다 누름."""
        act = "data-go" in sel or "data-adone" in sel or "data-rmsave" in sel or sel in ("#startWorkout", "#saveSession", "#nextSession", "#cancelWorkout", "#rmSetupSave", "#accAdd")
        if act:
            wait = 0.32 - (time.monotonic() - self.acted)
            if wait > 0: self.page.wait_for_timeout(wait * 1000)
        self.page.click(sel)
        if act: self.acted = time.monotonic()
        self.settle()

    def tab(self, name):
        self.page.click(f'[data-tab="{name}"]'); self.page.wait_for_timeout(60)

    def view(self, name, arg=None):
        """목록 → 상세 (주간·설정·기록)"""
        self._press(f'[data-view="{name}"]' + (f'[data-arg="{arg}"]' if arg else ""))

    def back(self):
        self._press("[data-close]")

    def readiness(self, v=4):
        """질문 한 장에 답하면 저절로 다음 장. v는 한 점수 또는 다섯 점수. 끝나면 '오늘 할 종목' 화면."""
        for k, x in zip(QS, v if isinstance(v, list) else [v] * 5):
            self.page.click(f'[data-q="{k}"][data-v="{x}"]')
            self.page.wait_for_selector(f'[data-q="{k}"]', state="detached")
        self.page.wait_for_selector("#startWorkout"); self.settle()

    def start_workout(self):
        self._press("#startWorkout")

    def order(self):
        """운동 중 어느 화면에서든 '오늘 순서'로"""
        p = self.page
        if p.locator("#saveSession").count(): return
        if p.locator('[data-go="restgo"]').count(): self._press('[data-go="restgo"]')
        if p.locator('[data-go="restgo"]').count() == 0 and p.locator("#saveSession").count() == 0:
            self._press('[data-view="order"]'); self.settle()

    def focus(self, key):
        self.order(); self._press(f"[data-focus='{key}']")

    def pick(self, lift, mode):
        """운동 전: 종목 화면에서 바로. 운동 중: 오늘 순서 → 종목 바꾸기(기록한 세트가 있으면 확인)."""
        p, during = self.page, self.page.locator("#startWorkout").count() == 0
        if during: self.order(); self.view("pick")
        self._press(f'[data-pick="{lift}"][data-m="{mode}"]')
        if p.locator("#changeYes").count(): self._press("#changeYes")
        if during and p.locator("[data-rmask]").count() == 0: self.back()

    def top(self, lift):
        """그 종목의 탑세트(경량이면 경량 세트) 화면까지 — 워밍업은 건너뜀"""
        self.focus(lift)
        if self.page.locator('[data-go="skipwarm"]').count(): self._press('[data-go="skipwarm"]')

    def open_log(self, lift, reps=None):
        """탑세트를 마치고 입력 화면까지. reps를 주면 −/+로 맞춤. 돌려주는 값은 화면에 적힌 목표 여유."""
        p = self.page
        self.top(lift)
        rir = p.inner_text(".rir").split("회")[0] if p.locator('[data-go="top"]').count() else None
        if rir: self._press('[data-go="top"]')
        if reps is not None: self.step("reps", reps)
        return rir

    def step(self, what, want):
        p = self.page
        for _ in range(30):
            d = want - int(p.eval_on_selector(f'[data-stepv="{what}"]', "e=>e.firstChild.nodeValue"))
            if not d: return
            p.click(f'[data-step="{what}"][data-d="{1 if d > 0 else -1}"]')
        raise AssertionError(f"{what}를 {want}로 맞추지 못함")

    def log_top(self, lift, reps, rir=None):
        """rir=None: 화면의 목표 여유를 고름 — 목표대로 했다는 뜻."""
        tgt = self.open_log(lift, reps)
        self._press(f'[data-rir="{tgt if rir is None else rir}"]')
        self._press('[data-go="log"]')

    def log_back(self, lift, i, reps):
        p = self.page
        if p.locator('[data-go="restgo"]').count(): self._press('[data-go="restgo"]')
        if p.locator('[data-go="back"]').count() == 0: self.focus(lift)
        check(f"백오프 {i+1} /" in p.inner_text("#p-today"), f"{lift} 백오프 {i+1} 차례가 아님: {p.inner_text('#p-today')[:80]}")
        self.step("back", reps); self._press('[data-go="back"]')

    def save(self):
        self.order(); self._press("#saveSession")

    def week_text(self):
        self.tab("week")
        return self.page.inner_text("#p-week").replace("\n", " ")

    def log_view(self, name, lift=None):
        self.tab("log"); self._press(f'[data-log="{name}"]')
        if lift: self._press(f'[data-lift="{lift}"]')
        self.page.wait_for_timeout(60)

    def edit_session(self, id, day=None):
        self.log_view("cal")
        if day: self._press(f'[data-day="{day}"]')
        self._press(f'[data-edit="{id}"]')

    def restore(self, st):
        p = self.page
        self.tab("set"); self.view("data")
        p.fill("#restoreIn", json.dumps({"config": st["config"], "sessions": st["sessions"]}))
        self._press("#restoreCheck"); self._press("#restoreApply"); p.wait_for_timeout(100)

QS = ["sleepDur", "sleepQual", "soreness", "stress", "energy"]
def one_line(t): return " ".join(t.split())
def add_acc(app, name):
    """오늘 순서 → 운동 추가 → 이름 입력. 돌려주는 값은 그 운동의 번호."""
    p = app.page
    app.order(); app._press("#accAdd")
    j = int(p.get_attribute("[data-acc][data-f='name']", "data-acc"))
    p.fill("[data-acc][data-f='name']", name); p.dispatch_event("[data-acc][data-f='name']", "change"); p.wait_for_timeout(60)
    return j

# ───────────────────────── 기존 기능 회귀 ─────────────────────────
def test_core_flow_save_and_summary(app):
    app.motion()
    p = app.open("2026-10-07", state())
    check(p.locator("[data-pick]").count() == 0 and p.locator("[data-q]").count() == 5, "피로도 입력 전에 종목 선택이 보이거나 질문이 한 장에 하나가 아님")
    app.readiness(4); app.start_workout()
    check(p.locator("[data-q]").count() == 0, "운동 시작 후에도 피로도 입력란이 남음")
    app.pick("squat", "strength"); app.focus("squat")
    check(p.locator(".segs i").count() >= 3 + 2 and "워밍업" in p.inner_text("#p-today"), "워밍업 세트가 없음")
    app.log_top("squat", 3); app.log_back("squat", 0, 3); app.save()
    check(p.locator("#sumCard").is_visible(), "저장 후 요약이 없음")
    last = app.stored()["sessions"][-1]["lifts"]["squat"]
    check(last["backReps"] == [3], f"백오프 기록이 틀림: {last}")
    p.click("#nextSession"); app.settle()
    check(p.locator('[data-q="sleepDur"]').count() == 5, "다음 세션 준비 후 첫 질문이 돌아오지 않음")

def test_cancel_workout(app):
    app.motion()
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3)
    app.order(); p.click("#cancelWorkout"); p.wait_for_timeout(60)
    check(p.locator("#modalWrap #cancelConfirm").is_visible(), "기록한 세트가 있는데 확인 모달 없이 취소됨")
    p.click("#cancelYes"); p.wait_for_timeout(400)
    check(p.locator('[data-q="sleepDur"]').count() == 5 and len(app.stored()["sessions"]) == 0, "취소 후 처음으로 돌아가지 않음")

def test_deload_rollover_and_cycle(app):
    p = app.open("2026-10-14", state(anchor="2026-09-07", deload_week="2026-10-05"))
    t = app.week_text()
    check("훈련 블록 1 / 4주차" in t, f"디로드 후 1주차가 아님: {t[:120]}")
    app.view("block")
    check("2사이클" in p.inner_text("#p-week"), "디로드 후 2사이클이 아님")

def test_log_tab_renders(app):
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2, back=[3, 3])}),
          sess("b", "2026-10-06", {"bench": lift(85, 3, 2)}, [{"name": "바벨 로우", "group": "back", "sets": [{"w": 60, "r": 10}]}])]
    p = app.open("2026-10-07", state(sessions=ss))
    app.tab("log")
    check(p.locator("#calVerdict").count() == 1 and p.locator(".cal").count() == 1, "달력이 그려지지 않음")
    app.log_view("sets"); check(p.locator(".wbars").count() == 1, "세트 막대가 그려지지 않음")
    app.log_view("rm"); check(p.locator(".gr").count() == 1, "1RM 그림이 그려지지 않음")
    app.log_view("fit"); check(p.locator(".fit .pt").count() == 2, "컨디션 점이 그려지지 않음")

def test_restore(app):
    p = app.open("2026-10-07", state())
    app.restore(state(sessions=[sess("r1", "2026-09-01", {"bench": lift(80, 5, 2)})]))
    check(len(app.stored()["sessions"]) == 1, "복원되지 않음")

# ───────────────────────── v13 ─────────────────────────
def test_readiness_has_no_kind_badges(app):
    p = app.open("2026-10-07", state())
    t = p.inner_text("#p-today")
    check("객관" not in t and "주관" not in t, "피로도 문항에 객관·주관 표시가 남아 있음")

def rx_of(app, lift):
    app.top(lift); p = app.page; app.settle()
    return {"kg": p.inner_text("#kgNow"), "meta": one_line(p.inner_text(".mid"))}

def test_intensity_ranges_by_tier(app):
    # 1RM 스쿼트 140 · 근력: 양호 85%(119→원판 120) / 경고 80%, 볼륨 75% / 70%, 경량 70% / 60%
    cases = [(5, "strength", "120"), (1, "strength", "112.5"), (5, "volume", "105"), (1, "volume", "97.5"),
             (5, "light", "97.5"), (1, "light", "85")]
    for v, mode, kg in cases:
        p = app.open("2026-10-07", state())
        app.readiness(v); app.start_workout(); app.pick("squat", mode)
        got = rx_of(app, "squat")
        check(got["kg"] == kg, f"{mode} 피로도 {v}점대 무게가 {kg}가 아님: {got}")
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    check(" 3회 " in rx_of(app, "squat")["meta"], "근력 탑세트 반복이 3회가 아님")
    app.pick("squat", "volume")
    check(" 8회 " in rx_of(app, "squat")["meta"], "볼륨 탑세트 반복이 8회가 아님")

def test_strength_backoff_counts_volume_does_not(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3); app.log_back("squat", 0, 3)
    app.pick("bench", "volume"); app.log_top("bench", 8); app.log_back("bench", 0, 8)
    app.save()
    rec = app.stored()["sessions"][-1]["lifts"]
    check(rec["squat"]["backPct"] == 80 and rec["bench"]["backPct"] < 80, f"백오프 강도 저장이 틀림: {rec}")
    now = p.eval_on_selector_all("#sumCard [data-now]", "a => a.map(e => e.textContent)")
    check(now == ["2", "0", "0"], f"≥80% 세트는 근력 스쿼트 탑+백오프 2세트여야 함: {now}")

def test_legacy_records_keep_counts_and_edit(app):
    old_vol = {"weight": 112.5, "reps": 5, "rir": 2, "mode": "volume", "pct": 80, "backReps": [5, 5], "e1rm": 140}
    old_str = {"weight": 120, "reps": 3, "rir": 2, "mode": "strength", "pct": 85, "backReps": [3, 3], "e1rm": 140}
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-06", {"squat": old_vol, "bench": old_str})]))
    app.tab("log")
    check("80% 이상 4세트" in p.inner_text("#sc-a"), f"이전 기록의 ≥80% 세트(볼륨 탑1 + 근력 탑1·백오프2)가 바뀜: {p.inner_text('#sc-a')}")
    app.edit_session("a"); p.fill("[data-ef='reps'][data-lift='bench']", "5"); app._press("[data-esave='a']")
    b = app.stored()["sessions"][0]["lifts"]["bench"]
    check(b["surplus"] == 2, f"이전 기록 수정 시 여유 반복 계산이 틀림: {b}")
    app.settle()
    check("80% 이상 4세트" in p.inner_text("#sc-a"), "예전 기록을 고치면 ≥80% 세트 수가 바뀜")

def test_acc_spacing_variants_are_one_exercise(app):
    hist = [sess("a", "2026-10-01", {}, [{"name": "랫풀다운", "group": "back", "sets": [{"w": 50, "r": 10}]}]),
            sess("b", "2026-10-02", {}, [{"name": "랫 풀다운", "group": "back", "sets": [{"w": 50, "r": 11}]}]),
            sess("c", "2026-10-03", {}, [{"name": "랫 풀 다운", "group": "back", "sets": [{"w": 50, "r": 9}]}])]
    p = app.open("2026-10-07", state(sessions=hist))
    names = {a["name"] for s in app.stored()["sessions"] for a in s["acc"]}
    check(len(names) == 1, f"띄어쓰기만 다른 기록이 하나로 합쳐지지 않음: {names}")
    app.readiness(4); app.start_workout()
    j = add_acc(app, " 랫풀 다운 ")
    check(p.input_value("[data-acc][data-f='name']") == list(names)[0], "입력한 이름이 기존 표기로 맞춰지지 않음")
    app._press('[data-go="accok"]')
    check(p.locator(f"[data-aw='{j}'][data-s='0']").input_value() == "50", "띄어쓰기가 달라 지난 기록을 못 찾음")

def test_acc_rename_to_spacing_variant_merges(app):
    hist = [sess("a", "2026-10-01", {}, [{"name": "페이스풀", "group": "shoulder", "sets": [{"w": 20, "r": 12}]}]),
            sess("b", "2026-10-03", {}, [{"name": "덤벨 컬", "group": "other", "sets": [{"w": 10, "r": 12}]}])]
    p = app.open("2026-10-07", state(sessions=hist))
    app.tab("set"); app.view("lib")
    p.fill('[data-libname][data-from="덤벨 컬"]', "페이스 풀")
    p.locator(".librow", has=p.locator('[data-from="덤벨 컬"]')).locator("button").click(); p.wait_for_timeout(80)
    names = sorted(a["name"] for s in app.stored()["sessions"] for a in s["acc"])
    check(names == ["페이스풀", "페이스풀"], f"띄어쓰기만 다른 기존 이름으로 합쳐지지 않음: {names}")

def test_acc_new_name_matches_default_spelling(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); add_acc(app, "사이드레터럴레이즈")
    check(p.input_value("[data-acc][data-f='name']") == "사이드 레터럴 레이즈", "기본 목록 표기로 맞춰지지 않음")
    check(p.input_value("[data-acc][data-f='group']") == "shoulder", "부위가 자동 지정되지 않음")

# ───────────────────────── v14 ─────────────────────────
def test_cycle_reset(app):
    p = app.open("2026-10-14", state(anchor="2026-09-28", cycle=4))
    app.tab("week")
    check(p.locator("#cycleReset").count() == 0, "사이클 초기화가 목록에 바로 나와 있음")
    app.view("block"); p.click("#cycleReset"); p.wait_for_timeout(60)
    check(p.locator("#cycleConfirm").is_visible(), "사이클 초기화가 확인 없이 실행됨")
    p.click("#cycleNo"); p.wait_for_timeout(60)
    check(app.stored()["config"]["cycle"] == 4, "취소했는데 사이클이 바뀜")
    p.click("#cycleReset"); p.click("#cycleYes"); p.wait_for_timeout(80)
    c = app.stored()["config"]
    check(c["cycle"] == 1 and c["deloadAnchor"] == "2026-10-12" and c["deloadWeek"] is None, f"1사이클 1주차로 돌아가지 않음: {c}")
    t = one_line(p.inner_text("#p-week"))
    check("1주차 1사이클" in t, f"훈련 블록 표시가 1사이클 1주차가 아님: {t}")

def test_back_shoulder_sets_target(app):
    acc = [{"name": "바벨 로우", "group": "back", "sets": [{"w": 60, "r": 10}] * 3}]
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-06", {"bench": lift(85, 3, 2)}, acc)]))
    t = app.week_text()
    check("등 3 / 6세트 · 1일" in t, f"등 표시 문구가 다름: {t}")
    w = p.locator("#p-week .meter", has=p.locator('[data-view="back"]')).locator(".fill").evaluate("e=>parseFloat(e.style.width)")
    check(w == 50, f"등 막대가 세트 기준(3/6)으로 차지 않음: {w}")
    check(p.locator("[data-warn='back']").count() == 0, "등을 1일 했는데 주의 표시가 뜸")
    app.view("back")
    check("바벨 로우" in p.inner_text("#p-week") and "60 kg 10 · 10 · 10회" in p.inner_text("#p-week"), "등 상세에 이번 주 운동이 없음")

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
    app.motion()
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
    app.motion()
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 4); app.order()
    p.click("#saveSession"); p.wait_for_timeout(120)
    check(float(p.eval_on_selector("#prCard", "e=>getComputedStyle(e).transform.split(',')[0].replace('matrix(','')")) != 1, "튀어 오르는 중이 아님")
    p.wait_for_timeout(650)
    n = p.inner_text("#prCard .prhead span")
    check(n != "144 kg" and 140 <= float(n.split()[0]) < 144, f"무게가 지난 최고에서 올라가는 중이 아님: {n}")
    check(p.locator("#prWrap .fxbit").count() > 0, "꽃가루가 없음")
    p.wait_for_timeout(3000)
    check(p.inner_text("#prCard .prhead span") == "144 kg", "무게가 새 기록에서 멈추지 않음")
    check(p.locator("#prWrap .fxbit").count() == 0, "꽃가루가 남아 있음")

def test_pr_popup_reduced_motion(app):
    app.new_context(reduced_motion="reduce")
    p = app.open("2026-10-07", state(sessions=pr_hist()))
    app.readiness(5); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 4); app.save()
    check(p.inner_text("#prCard .prhead span") == "144 kg" and p.locator(".fxbit").count() == 0, "동작 줄이기에서도 숫자·꽃가루가 움직임")

# ───────────────────────── v15 · 기록 보호 ─────────────────────────
def test_modal_escape_and_backdrop_cancel(app):
    p = app.open("2026-10-14", state(anchor="2026-09-28", cycle=4))
    app.tab("week"); app.view("block")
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
    app.edit_session("a", "2026-10-05")
    p.click("[data-del='a']"); p.wait_for_timeout(60)
    check(p.locator("#delConfirm").is_visible() and "10/5 세션을 지울까요?" in p.inner_text("#delConfirm"), "세션 삭제가 확인 없이 실행됨")
    p.click("#delNo"); p.wait_for_timeout(60)
    check(len(app.stored()["sessions"]) == 2, "취소했는데 지워짐")
    p.click("[data-del='a']"); p.wait_for_timeout(60); p.click("#delYes"); p.wait_for_timeout(80)
    check([s["id"] for s in app.stored()["sessions"]] == ["b"], "확인 후 지워지지 않음")
    app.tab("set"); app.view("data")
    p.click("#resetAll"); p.wait_for_timeout(60)
    check(p.locator("#resetConfirm").count() == 1 and "세션 1건" in p.inner_text("#resetConfirm"), "전체 초기화가 확인 없이 실행됨")
    p.click("#resetNo"); p.wait_for_timeout(60)
    check(app.stored()["sessions"][0]["id"] == "b", "취소했는데 초기화됨")
    p.click("#resetAll"); p.wait_for_timeout(60); p.click("#resetYes"); p.wait_for_timeout(80)
    check(all(s.get("example") for s in app.stored()["sessions"]), "확인 후 초기화되지 않음")

def test_clear_draft_asks_only_with_sets(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    app.tab("set"); app.view("data"); p.click("#clearDraft"); p.wait_for_timeout(60)
    check(p.locator("#draftConfirm").count() == 0 and app.stored()["draft"] is None, "기록한 세트가 없는데 물음")
    app.tab("today"); app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3)
    app.tab("set"); app.view("data"); p.click("#clearDraft"); p.wait_for_timeout(60)
    check(p.locator("#draftConfirm").count() == 1 and "1세트" in p.inner_text("#draftConfirm"), "기록한 세트가 있는데 묻지 않음")
    p.click("#draftNo"); p.wait_for_timeout(60)
    check(app.stored()["draft"]["log"]["squat"]["reps"] == 3, "취소했는데 비워짐")
    p.click("#clearDraft"); p.wait_for_timeout(60); p.click("#draftYes"); p.wait_for_timeout(80)
    check(app.stored()["draft"] is None, "확인 후 비워지지 않음")

def test_save_warns_unapplied_top_set(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("bench", "strength"); app.log_top("bench", 3)
    app.pick("squat", "strength"); app.open_log("squat", 3)
    app.save()
    check(p.locator("#saveConfirm").count() == 1 and "스쿼트 탑세트" in p.inner_text("#saveConfirm"), "적었는데 확정 안 된 탑세트를 묻지 않음")
    p.click("#saveBack"); p.wait_for_timeout(60)
    check(len(app.stored()["sessions"]) == 0, "돌아가기인데 저장됨")
    app.settle(); app.save(); p.eval_on_selector("#saveAnyway", "b => { b.click(); b.click(); }"); p.wait_for_timeout(150)
    check(len(app.stored()["sessions"]) == 1, "그대로 저장을 두 번 누르면 두 번 저장됨")
    rec = app.stored()["sessions"][-1]["lifts"]
    check("bench" in rec and "squat" not in rec, f"그대로 저장 결과가 틀림: {rec}")

def old_draft(**k):
    """v18까지의 임시저장 — flow가 없고, 종목별 입력 칸을 아무 순서로나 적을 수 있었음"""
    return dict({"date": "2026-10-07", "readiness": {q: 4 for q in QS}, "started": True, "picked": {"squat": "strength", "bench": None, "deadlift": None},
                 "log": {}, "acc": None, "focus": None, "rest": {"endsAt": 0, "label": ""}}, **k)

def test_save_warns_backoff_without_top(app):
    p = app.open("2026-10-07", state(draft=old_draft(log={"squat": {"back": ["", 3]}})))
    app.save()
    check(p.locator("#saveConfirm").count() == 1 and "스쿼트 탑세트" in p.inner_text("#saveConfirm"), "백오프만 적고 탑세트 없는 종목을 묻지 않음")

def test_save_no_warn_for_untouched(app):
    hist = [sess("a", "2026-10-03", {}, [{"name": "바벨 로우", "group": "back", "sets": [{"w": 60, "r": 10}] * 3}])]
    p = app.open("2026-10-07", state(sessions=hist))
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.log_top("bench", 3); app.save()
    check(p.locator("#saveConfirm").count() == 0 and p.locator("#sumCard").is_visible(), "손대지 않은 종목·미리 채운 보조운동 때문에 물음")
    check(list(app.stored()["sessions"][-1]["lifts"]) == ["bench"], "하지 않은 종목이 기록됨")

def test_save_warns_touched_acc_and_escapes_name(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("bench", "strength"); app.log_top("bench", 3)
    add_acc(app, '<b>x"'); app._press('[data-go="accok"]')
    check('<b>x"' in p.inner_text(".lift"), "보조운동 화면에서 이름이 HTML로 해석됨")
    app.save()
    check(p.locator("#saveConfirm").count() == 1, "손댄 보조운동에 완료한 세트가 없는데 묻지 않음")
    t = p.inner_text("#saveConfirm")
    check('<b>x" — [세트 완료] 안 누름' in t and p.locator("#saveConfirm li b").count() == 0, f"보조운동 확인 목록이 틀리거나 이름이 HTML로 해석됨: {t}")

def test_typed_top_reps_survive_switching_item(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.open_log("squat", 4); app.focus("bench"); app.focus("squat")
    check(p.inner_text('[data-stepv="reps"]') == "4", "다른 종목에 갔다 오면 적은 반복수가 사라짐")
    app.log_top("bench", 3); app.save()
    check(p.locator("#saveConfirm").count() == 1 and "스쿼트 탑세트" in p.inner_text("#saveConfirm"), "적어 두고 옮긴 탑세트를 묻지 않음")

def test_save_no_warn_after_switching_to_light(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.open_log("squat", 3)
    app.pick("squat", "light"); app.top("squat"); app._press('[data-go="light"]')
    app.save()
    check(p.locator("#saveConfirm").count() == 0, "경량으로 바꾼 종목에 탑세트 경고가 뜸")

# ───────────────────────── v15 · 첫 실행·추천 ─────────────────────────
def test_examples_not_in_tier_baseline(app):
    p = app.open("2026-10-07")            # 저장된 상태 없음 → 예시 6건(점수 평균 17.2)
    skip_setup(app); app.readiness([4, 4, 4, 4, 3])
    check(p.get_attribute(".tier", "data-t") == "neutral", "예시 기록이 피로도 기준선에 섞임(19점이 '양호'로 나옴)")

def test_readiness_wording(app):
    p = app.open("2026-10-07", state())
    seen, first = [], p.inner_text('[data-q="sleepDur"][data-v="5"]')
    for k in QS:
        seen.append(one_line(p.inner_text("#p-today h1"))); p.click(f'[data-q="{k}"][data-v="4"]')
        p.wait_for_selector(f'[data-q="{k}"]', state="detached")
    check("근육 · 관절 컨디션" in seen and "정신적 여유 (스트레스 적음)" in seen, f"문항 문구가 바뀌지 않음: {seen}")
    check(first == "7시간 이상", f"수면 첫 답이 '7시간 이상'이 아님: {first}")

def rm_how(p, k, how, **v):
    """기준 무게 한 장: 방식을 고르고 값을 넣음"""
    p.click(f'[data-rmhow="{k}"][data-v="{how}"]'); p.wait_for_timeout(40)
    for f, x in v.items():
        s = f'[data-rmin="{k}"][data-f="{f}"]'
        p.select_option(s, x) if f == "rir" else p.fill(s, x)

def rm_next(app): app._press('[data-go="rmnext"]')

def skip_setup(app):
    p = app.page
    for k in ["squat", "bench", "deadlift"]: rm_how(p, k, "later"); rm_next(app)

def test_first_run_setup_card(app):
    app.motion()
    p = app.open("2026-10-07")                       # 새 사용자(예시 6건)
    check(p.locator("#rmSetup").is_visible() and p.locator("[data-q]").count() == 0, "첫 화면이 기준 무게가 아님")
    rm_how(p, "squat", "rm", rm="100"); rm_next(app)
    rm_how(p, "bench", "set", w="60", r="5"); rm_next(app)
    check(p.locator('[data-rmhow="bench"]').count() == 3, "여유를 고르지 않았는데 넘어감")
    p.select_option('[data-rmin="bench"][data-f="rir"]', "2")
    check("74" in p.inner_text('[data-rmest="bench"]'), "최근 세트 추정값(60×5 @2 → 74)이 안 보임")
    rm_next(app); app._press('[data-go="rmback"]')
    check(p.input_value('[data-rmin="bench"][data-f="w"]') == "60", "앞 장으로 돌아오면 적은 값이 사라짐")
    rm_next(app); rm_how(p, "deadlift", "later"); p.click("#rmSetupSave"); app.settle()
    c = app.stored()["config"]
    check(c["oneRM"] == {"squat": 100, "bench": 74, "deadlift": 170} and c["rmKnown"] == {"squat": True, "bench": True, "deadlift": False} and c["rmSet"], f"저장 값이 틀림: {c}")
    ss = app.stored()["sessions"]
    check(len(ss) == 6 and all(s.get("example") for s in ss), "기준 무게만 정했는데 세션이 생김")
    check(p.locator("#rmSetup").count() == 0 and p.locator("[data-q]").count() == 5, "저장 후 질문으로 넘어가지 않음")

def test_setup_all_later_closes_card(app):
    p = app.open("2026-10-07"); skip_setup(app)
    c = app.stored()["config"]
    check(c["rmSet"] and not any(c["rmKnown"].values()) and p.locator("#rmSetup").count() == 0, f"모두 나중에 → 기준 무게 화면이 닫히지 않음: {c}")

def test_setup_card_migration(app):
    p = app.open("2026-10-07", state(rm_set=None))
    check(p.locator("#rmSetup").count() == 1, "새 사용자에게 카드가 없음")
    p = app.open("2026-10-07", state(rm_set=None, sessions=[sess("a", "2026-10-01", {"squat": lift(120, 3, 2)})]))
    check(p.locator("#rmSetup").count() == 0 and all(app.stored()["config"]["rmKnown"].values()), "기존 사용자(실제 세션)에게 카드가 뜸")
    p = app.open("2026-10-07", state(rm_set=None, rm={"squat": 150, "bench": 100, "deadlift": 170}))
    check(p.locator("#rmSetup").count() == 0, "1RM을 바꿔 둔 사용자에게 카드가 뜸")

def test_restore_old_backup_is_existing_user(app):
    p = app.open("2026-10-07")
    app.restore(state(rm_set=None, sessions=[sess("r1", "2026-09-01", {"bench": lift(80, 5, 2)})]))
    app.tab("today")
    check(p.locator("#rmSetup").count() == 0 and app.stored()["config"]["rmSet"] is True, "예전 백업을 복원했는데 새 사용자 화면이 뜸")

def test_reset_all_returns_setup_card(app):
    p = app.open("2026-10-07", state())
    app.tab("set"); app.view("data")
    p.click("#resetAll"); p.wait_for_timeout(60); p.click("#resetYes"); p.wait_for_timeout(80)
    app.tab("today")
    check(p.locator("#rmSetup").count() == 1 and app.stored()["config"]["rmSet"] is False, "전체 초기화 후 새 사용자 상태가 아님")

def test_unknown_lift_asks_inside_card(app):
    p = app.open("2026-10-07", state(known={"squat": True, "bench": True, "deadlift": False}))
    app.readiness(4); app.start_workout(); app.pick("deadlift", "light"); app.settle()
    check(p.locator("[data-rmask='deadlift']").count() == 1, "기준 무게 없는 종목을 골라도 묻지 않음")
    rm_how(p, "deadlift", "rm", rm="180"); app._press("[data-rmsave='deadlift']")
    c = app.stored()["config"]
    check(c["oneRM"]["deadlift"] == 180 and c["rmKnown"]["deadlift"] and app.stored()["draft"]["picked"]["deadlift"] == "light", f"기준 무게를 넣은 뒤 고른 모드가 적용되지 않음: {c}")
    app.back(); app.top("deadlift")
    check(p.locator('[data-go="light"]').count() == 1, "기준 무게를 넣은 뒤 처방이 나오지 않음")

def test_settings_rm_marks_known_and_week_skips_unknown(app):
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}), sess("b", "2026-10-06", {"squat": lift(120, 3, 2)})]
    p = app.open("2026-10-07", state(sessions=ss, known={"squat": True, "bench": False, "deadlift": True}))
    app.tab("week")
    check(p.locator("[data-warn='bench']").count() == 0 and p.locator("[data-warn='deadlift']").count() == 1, "기준 무게 없는 종목에 주간 '!'가 붙음")
    app.tab("set"); app.view("rm"); p.fill('[data-rm="bench"]', "90"); p.dispatch_event('[data-rm="bench"]', "change"); p.wait_for_timeout(80)
    c = app.stored()["config"]
    check(c["rmKnown"]["bench"] is True and c["oneRM"]["bench"] == 90, "설정 탭에서 1RM을 넣었는데 rmKnown이 거짓")

def picks(p):
    return {k: next((m for m in ["strength", "volume", "light"] if p.locator(f'[data-pick="{k}"][data-m="{m}"][aria-pressed="true"]').count()), None)
            for k in ["squat", "bench", "deadlift"]}

def test_recommend_skips_yesterday_lower(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-06", {"squat": lift(120, 3, 2)})]))
    app.readiness(4)
    check(picks(p) == {"squat": None, "bench": "strength", "deadlift": None}, f"어제 스쿼트인데 추천이 틀림: {picks(p)}")

def test_recommend_deficit_and_volume(app):
    sq = dict(lift(120, 3, 2, back=[3, 3, 3, 3]), backPct=80)            # 이번 주 스쿼트 ≥80% 5세트(하한 4 채움)
    p = app.open("2026-10-09", state(sessions=[sess("a", "2026-10-06", {"squat": sq})]))
    app.readiness(4)
    check(picks(p) == {"squat": None, "bench": "strength", "deadlift": "strength"}, f"부족분 기준 추천이 틀림: {picks(p)}")
    bn = dict(lift(85, 3, 2, back=[3, 3, 3, 3]), backPct=80)             # 벤치 5세트 = 하한 5 → 볼륨
    p = app.open("2026-10-09", state(sessions=[sess("b", "2026-10-07", {"bench": bn})]))
    app.readiness(4)
    check(picks(p)["bench"] == "volume", f"하한을 채운 종목이 볼륨이 아님: {picks(p)}")

def test_recommend_monday_after_sunday_and_unknown(app):
    p = app.open("2026-10-12", state(sessions=[sess("a", "2026-10-11", {"deadlift": lift(150, 3, 2)})],
                                     known={"squat": True, "bench": False, "deadlift": True}))
    app.readiness(4)
    check(picks(p) == {"squat": None, "bench": None, "deadlift": None}, f"월요일·기준 무게 없는 종목 처리 틀림: {picks(p)}")

def test_recommend_keeps_user_choice(app):
    app.motion()
    p = app.open("2026-10-07", state())
    app.readiness(4); app.pick("bench", ""); app.reload()
    check(picks(p)["bench"] is None and picks(p)["squat"] == "strength", f"새로고침하면 사용자가 바꾼 선택이 덮어써짐: {picks(p)}")
    app._press('[data-go="qback"]'); p.click('[data-q="energy"][data-v="5"]'); p.wait_for_selector("#startWorkout"); app.settle()
    check(picks(p)["bench"] is None, "질문을 고치고 오면 추천이 다시 골라짐")
    app.pick("squat", ""); app.start_workout()
    check(not any(app.stored()["draft"]["picked"].values()), "모두 뺐는데 시작할 때 추천이 다시 골라짐")

def test_recommend_skips_lift_saved_today(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-07", {"squat": lift(120, 3, 2)})]))
    app.readiness(4)
    check(picks(p) == {"squat": None, "bench": "strength", "deadlift": None}, f"오늘 이미 스쿼트를 저장했는데 하체를 또 추천: {picks(p)}")

def test_setup_set_below_bar_rejected(app):
    p = app.open("2026-10-07")
    rm_how(p, "squat", "set", w="5", r="5", rir="2"); rm_next(app)
    check(p.locator('[data-rmhow="squat"]').count() == 3 and "20" in p.inner_text("#toast"), "빈 봉보다 가벼운 추정 1RM이 저장됨")

# ───────────────────────── v15 · 처방 보정 ─────────────────────────
def tier_at(app, st, vals):
    p = app.open("2026-10-07", st); app.readiness(vals)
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
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.open_log("squat", 3)
    check(p.locator('[data-rir][aria-pressed="true"]').count() == 0, "여유가 골라진 채 시작함")
    labels = p.eval_on_selector_all("[data-rir]", "a => a.map(o => [o.textContent, o.getAttribute('aria-label')])")
    check([x[0] for x in labels] == ["0", "1", "2", "3", "4", "5+"] and labels[0][1] == "0회 · 더는 못 함" and labels[5][1] == "5회 이상", f"여유 선택지가 다름: {labels}")
    app._press('[data-go="log"]')
    check("남은 여유를 고르세요" in p.inner_text("#toast"), "여유를 안 골랐는데 안내가 없음")
    check(p.locator('[data-go="log"]').count() == 1 and app.stored()["draft"]["log"] == {}, "여유 없이 탑세트가 확정됨")

def test_rir_choice_survives_switching_item(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.pick("bench", "strength")
    app.open_log("squat"); p.click('[data-rir="1"]')
    app.focus("bench"); app.focus("squat")
    check(p.get_attribute('[data-rir="1"]', "aria-pressed") == "true", "다른 종목에 갔다 오면 고른 여유가 사라짐")

def test_low_rir_lowers_base_rm(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength")
    w = float(rx_of(app, "squat")["kg"])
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
    for sid, k, d in (("o", "squat", "2026-10-05"), ("n", "bench", "2026-10-06")):
        app.edit_session(sid, d)
        p.select_option(f'[data-ef="rir"][data-lift="{k}"]', "0"); p.click(f'[data-esave="{sid}"]'); app.settle()
    ss = {s["id"]: s for s in app.stored()["sessions"]}
    check(ss["o"]["lifts"]["squat"]["surplus"] == 0, f"예전 기록이 새 식으로 다시 계산됨: {ss['o']['lifts']['squat']}")
    check(ss["n"]["lifts"]["bench"]["surplus"] == -2, f"새 기록이 새 식으로 다시 계산되지 않음: {ss['n']['lifts']['bench']}")

def test_week_shows_volume_sets_and_message(app):
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)
    ss = [sess("a", "2026-10-05", {"squat": vol}), sess("b", "2026-10-06", {"bench": lift(85, 3, 2, back=[3, 3])})]
    p = app.open("2026-10-07", state(sessions=ss))
    t = app.week_text()
    check("0 / 4–6세트 · 볼륨 3" in t, f"스쿼트 볼륨 세트 표시가 없음: {t}")
    check("볼륨" not in p.inner_text("#p-week .meter:has([data-sets='bench'])"), "볼륨 세트가 없는 종목에 볼륨 표시가 붙음")
    p.click("[data-warn='squat']"); p.wait_for_timeout(60)
    check("볼륨 3세트는 따로 셉니다." in p.inner_text("#warnPop"), "볼륨이 있는 종목의 '!' 문구가 다름")

def test_volume_sets_exclude_heavy_counted(app):
    # 예전 볼륨 기록: 탑세트 80%(≥80%로 셈) + 백오프 75% 2세트 → ≥80% 1 · 볼륨 2 (합 3 = 실제 세트 수)
    old = {"weight": 112.5, "reps": 5, "rir": 2, "mode": "volume", "pct": 80, "backReps": [5, 5], "e1rm": 140}
    ss = [sess("a", "2026-10-05", {"squat": old}), sess("b", "2026-10-06", {})]
    app.open("2026-10-07", state(sessions=ss))
    t = app.week_text()
    check("1 / 4–6세트 · 볼륨 2" in t, f"≥80%로 센 세트를 볼륨 세트로 또 세거나 빠뜨림: {t}")

def tip_text(p, key):
    p.click(f'[data-tip="{key}"]'); p.wait_for_timeout(60)
    t = p.inner_text("#warnPop"); p.click(f'[data-tip="{key}"]'); p.wait_for_timeout(40)
    return t

def test_log_bars_show_volume_sets(app):
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": vol})]))
    app.log_view("sets", "squat")
    check(p.locator(".wbars .volbar").count() == 1, "주별 막대에 볼륨 세트 막대가 없음")
    check("테두리만 있는 막대는 볼륨 세트입니다" in tip_text(p, "bars"), "'?'에 볼륨 막대 설명이 없음")
    app.log_view("sets", "bench")
    check(p.locator(".wbars .volbar").count() == 0 and "볼륨" not in tip_text(p, "bars"), "볼륨이 없는 종목에 볼륨 설명이 붙음")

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
    m = rx_of(app, "squat")["meta"]
    check("5회 여유 남기기" in m, f"전제: 목표 여유가 5가 아님: {m}")
    app.log_top("squat", 3, 4); app.save()
    check(app.stored()["config"]["oneRM"]["squat"] == 140, f"목표 여유 5에서 4회 남김으로 기준 1RM이 내려감: {app.stored()['config']['oneRM']}")

def test_shortfall_notice_does_not_ask_manual_rm_change(app):
    # 기준 1RM은 기록마다 이미 자동으로 내려가므로, 안내가 손으로 또 내리라고 하면 두 번 깎게 됨
    short = dict(lift(120, 3, 1), surplus=-1, tgtReps=3, tgtRir=2, sfx=2)
    ss = [sess(f"s{i}", d, {"squat": dict(short)}) for i, d in enumerate(["2026-09-28", "2026-10-01", "2026-10-05"])]
    p = app.open("2026-10-07", state(sessions=ss)); app.log_view("rm", "squat")
    p.click("[data-warn='lift-squat']"); p.wait_for_timeout(60); t = p.inner_text("#warnPop")
    check("모자랐습니다" in t, f"전제: 부족 안내가 없음: {t[:300]}")
    check("조정하세요" not in t, "부족 안내가 기준 1RM을 손으로 조정하라고 함")

# ───────────────────────── v15 · 기록 탭 ─────────────────────────
def trend_state():
    vol = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)                     # 8+3 > 8 → 추이에서 뺌 (e1 143.5)
    light = {"weight": 85, "reps": 5, "rir": 4, "setsDone": 3, "heavySets": 0, "mode": "light", "pct": 60, "e1rm": None}
    dvol = lift(120, 6, 3, mode="volume", pct=70)                                  # 데드는 볼륨만
    return state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}),       # e1 140
                           sess("b", "2026-10-06", {"squat": lift(122.5, 3, 2)}),     # e1 142.9
                           sess("c", "2026-10-07", {"squat": vol, "deadlift": dvol}),
                           sess("d", "2026-10-07", {"squat": light})])

def trend_vals(p): return [x["v"] for x in json.loads(p.get_attribute("svg[data-pts]", "data-pts"))]

def test_trend_uses_low_rep_records_only(app):
    p = app.open("2026-10-08", trend_state()); app.log_view("rm", "squat")
    check(trend_vals(p) == [140, 142.9], f"추이에 볼륨·경량 기록이 섞임: {trend_vals(p)}")
    check(p.inner_text("#e1Verdict") == "+2.9 kg", f"블록 변화가 다름: {p.inner_text('#e1Verdict')}")
    check("반복+여유가 8을 넘는 볼륨 기록은" in tip_text(p, "trend"), "'?'에 추이 규칙이 없음")
    app.log_view("rm", "deadlift"); check("볼륨 기록만 있습니다" in p.inner_text(".view"), "볼륨만 있는 종목 안내가 없음")
    app.log_view("rm", "bench"); check("볼륨 기록만" not in p.inner_text(".view"), "기록이 없는 종목에 볼륨 안내가 붙음")

def test_trend_keeps_strength_overshoot(app):
    # 근력 모드는 반복+여유가 8을 넘어도 추이에 넣음 (110×7 @3 → e1 146.7)
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2)}), sess("b", "2026-10-06", {"squat": lift(110, 7, 3)})]
    p = app.open("2026-10-07", state(sessions=ss)); app.log_view("rm", "squat")
    check(trend_vals(p) == [140, 146.7], f"근력 기록이 반복+여유 때문에 빠짐: {trend_vals(p)}")

def stall_sessions(best_mode):
    first = lift(105, 8, 3, mode="volume", back=[8, 8], pct=75) if best_mode == "volume" else lift(125, 3, 2)   # e1 143.5 / 145.8
    return [sess("v", "2026-09-01", {"squat": first})] + [sess(f"s{i}", d, {"squat": lift(w, 3, 2)}) for i, (d, w) in enumerate(
        [("2026-09-08", 117.5), ("2026-09-15", 118.5), ("2026-09-22", 120), ("2026-09-29", 121)])]

def test_stall_ignores_high_rep_best(app):
    p = app.open("2026-10-07", state(sessions=stall_sessions("volume"))); app.log_view("rm", "squat")
    check(p.locator("[data-warn='lift-squat']").count() == 0, "볼륨 기록의 추정치 때문에 정체 경고가 뜸")
    p = app.open("2026-10-07", state(sessions=stall_sessions("strength"))); app.log_view("rm", "squat")
    p.click("[data-warn='lift-squat']"); p.wait_for_timeout(60)
    check("넘지 못했습니다" in p.inner_text("#warnPop"), "근력 기록이 정체인데 경고가 없음")

def test_summary_e1_ignores_high_rep(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 2)})]))
    app.readiness(4); app.start_workout(); app.pick("squat", "volume"); app.log_top("squat", 8); app.save()   # 8회 + 여유 2 > 8
    check(p.locator('#sumCard [aria-label="추정 1RM 변화"]').count() == 0, "반복+여유 > 8인 볼륨 기록으로 요약에 추정 1RM 변화가 나옴")
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(122.5, 3, 2)})]))
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.log_top("squat", 3, 2); app.save()
    check(p.inner_text('#sumCard [aria-label="추정 1RM 변화"]') == "-2.9 kg", "근력 기록의 추정 1RM 변화가 요약에 없음")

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
    p = app.open("2026-10-08", trend_state()); app.log_view("rm", "squat")
    texts = p.locator("svg[data-pts] text").all_text_contents()
    check("140" in texts and "142.9" in texts, f"추이 그래프에 첫 값·마지막 값이 함께 없음: {texts}")

def test_lift_history_list(app):
    p = app.open("2026-10-08", trend_state()); app.log_view("rm", "squat")
    check(p.inner_text('[data-view="hist"]') == "기록 4회", "기록 수가 경량·볼륨을 포함하지 않음")
    app.view("hist"); rows = [one_line(x) for x in p.locator(".hrow").all_inner_texts()]
    check(len(rows) == 4 and "10/7 (수)" in rows[0], f"최근 기록이 위에 오지 않음: {rows}")
    check(any("경량" in r and "85×5 ×3" in r and "–" in r for r in rows), f"경량 행이 다름: {rows}")
    check(any("볼륨" in r and "105×8 @3 · 8·8" in r and "–" in r for r in rows), f"볼륨 행이 다름: {rows}")
    check(any("근력" in r and "122.5×3 @2" in r and "142.9" in r for r in rows), f"근력 행이 다름: {rows}")

def test_lift_history_caps_rows(app):
    ss = [sess(f"s{i}", f"2026-09-{10+i:02d}", {"squat": lift(100 + i, 3, 2)}) for i in range(12)]
    p = app.open("2026-10-07", state(sessions=ss)); app.log_view("rm", "squat"); app.view("hist")
    rows = p.locator(".hrow").all_inner_texts()
    check(len(rows) == 11 and "… 2회 더" in rows[-1], f"목록이 최근 10개 + '… n회 더'가 아님: {len(rows)} {rows[-1:]}")

def total3(p): return [one_line(p.inner_text(f'.sheet [data-row="{k}"]')) for k in ["squat", "bench", "deadlift"]] + [one_line(p.inner_text("#total3 .val"))]

def test_total3_uses_best_e1rm(app):
    ss = [sess("a", "2026-10-01", {"squat": lift(120, 3, 2)}),                                       # 140
          sess("b", "2026-10-05", {"squat": lift(105, 8, 3, mode="volume", back=[8, 8], pct=75)}),   # 143.5 — 뺌
          sess("c", "2026-10-06", {"bench": lift(85, 3, 2)})]                                          # 99.2
    p = app.open("2026-10-07", state(sessions=ss, rm={"squat": 100, "bench": 90, "deadlift": 170})); app.log_view("rm")
    check("종목별 최고 추정 1RM을 더한 값입니다." in tip_text(p, "total"), "3대 합 설명이 다름")
    check([x.replace(" ", "") for x in total3(p)] == ["스쿼트10/1140kg", "벤치프레스10/699.2kg", "데드리프트–", "239.2kg"], f"3대 합·종목별 값이 다름: {total3(p)}")
    p = app.open("2026-10-07", state(sessions=[])); app.log_view("rm")
    check(total3(p)[3] == "–", "기록이 없는데 3대 합에 숫자가 나옴")

def test_total3_ignores_examples(app):
    p = app.open("2026-10-07"); app.log_view("rm")       # 새 사용자(예시 6건)
    check(p.locator("svg[data-pts]").count() == 1, "예시 기록이 없어 확인할 수 없음")
    check(total3(p) == ["스쿼트 –", "벤치프레스 –", "데드리프트 –", "–"], f"첫 저장 전 3대 합에 예시 값이 나옴: {total3(p)}")
    for v, i in (("cal", "#calVerdict"), ("sets", "#barsVerdict"), ("fit", "#fitVerdict")):
        app.log_view(v); check(p.inner_text(i) == "예시", f"{v}: 예시 표시가 없음")

def test_history_count_hidden_without_records(app):
    # 추이 점이 2개 미만이어도 기록이 있으면 '기록 n회'로 목록을 열 수 있고, 없으면 버튼이 없음
    p = app.open("2026-10-08", trend_state()); app.log_view("rm", "deadlift")
    check(p.inner_text('[data-view="hist"]') == "기록 1회", "볼륨만 있는 종목의 기록 수가 틀림")
    app.log_view("rm", "bench"); check(p.locator('[data-view="hist"]').count() == 0, "기록이 없는데 목록 버튼이 있음")

# ───────────────────────── 화면의 작은 문제 ─────────────────────────
def test_summary_shows_volume_sets(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "volume"); app.log_top("squat", 8); app.log_back("squat", 0, 8); app.save()
    t = one_line(p.inner_text(".sumn"))
    check(t == "2 세트 볼륨 2", f"고반복 볼륨만 한 날의 요약에 볼륨 세트가 없음: {t}")

def test_session_edit_rir_labels_match_today(app):
    app.new_context(viewport={"width": 390, "height": 844})
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 0)})]))
    app.edit_session("a")
    opts = p.locator('[data-ef="rir"][data-lift="squat"] option').all_inner_texts()
    check(opts == ["0회 · 더는 못 함", "1회", "2회", "3회", "4회", "5회 이상"], f"세션 수정의 남은 여유 문구가 오늘 탭과 다름: {opts}")
    check(p.locator('[data-ef="rir"][data-lift="squat"]').input_value() == "0", "저장된 여유가 골라져 있지 않음")
    w = p.locator('[data-ef="rir"][data-lift="squat"]').evaluate("e => { var a = e.offsetWidth; e.style.width = 'max-content'; return [a, e.offsetWidth]; }")
    check(w[0] >= w[1], f"휴대폰 폭에서 남은 여유 문구가 잘림: {w}")

def test_setup_all_later_shows_no_saved_toast(app):
    p = app.open("2026-10-07"); skip_setup(app)
    check("저장했습니다" not in p.locator("#toast").text_content(), "모두 나중에인데 저장했다고 알림")
    p = app.open("2026-10-07", state(rm_set=False))
    rm_how(p, "squat", "rm", rm="100"); rm_next(app); rm_next(app); rm_next(app)
    check("기준 무게를 저장했습니다" in p.locator("#toast").text_content(), "기준 무게를 넣었는데 저장 알림이 없음")

def test_progress_excludes_lift_waiting_for_rm(app):
    d = old_draft(picked={"squat": None, "bench": "strength", "deadlift": "strength"}, acc=[])
    p = app.open("2026-10-07", state(known={"squat": True, "bench": True, "deadlift": False}, draft=d)); app.order()
    t = one_line(p.inner_text("#progress"))
    check(t == "0 / " + p.inner_text('.orow:has([data-focus="bench"]) .v').split(" / ")[1] + "세트", f"기준 무게를 안 정한 종목이 진행 수에 잡힘: {t}")
    check("대기" in p.inner_text('.orow:has([data-focus="deadlift"])'), "기준 무게를 기다리는 종목이 끝난 것으로 보임")
    app.focus("deadlift"); check(p.locator("[data-rmask='deadlift']").count() == 1, "기다리는 종목을 눌러도 기준 무게를 묻지 않음")

def test_save_with_nothing_confirmed_says_so_at_once(app):
    p = app.open("2026-10-07", state())
    app.readiness(4); app.start_workout(); app.pick("squat", "strength"); app.open_log("squat", 3)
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
        p = app.open("2026-10-07", state(rm_set=False)); rm_how(p, "squat", "rm", rm="123")
        if how == "reset":
            app.tab("set"); app.view("data"); p.click("#resetAll"); p.wait_for_timeout(60); p.click("#resetYes")
        else: app.restore(state(rm_set=False))
        p.wait_for_timeout(100); app.tab("today")
        check(p.locator("#rmSetup").count() == 1, f"{how}: 기준 무게 화면이 없음")
        check(p.locator('[data-rmhow][aria-pressed="true"]').count() == 0 and p.locator("[data-rmin]").count() == 0, f"{how}: 예전에 적던 값이 남음")

def test_history_row_fits_phone(app):
    app.new_context(viewport={"width": 390, "height": 844})
    ss = [sess("a", "2026-10-05", {"deadlift": lift(182.5, 10, 5, back=[10, 10, 10, 10])})]
    p = app.open("2026-10-07", state(sessions=ss)); app.log_view("rm", "deadlift"); app.view("hist")
    w = p.locator(".hrow").evaluate("e => [e.scrollWidth, e.clientWidth]")
    check(w[0] <= w[1], f"긴 기록 줄이 넘침: {w}")
    check("10·10·10·10" in p.locator(".hrow").inner_text(), "세트 글이 잘림")

# ───────────────────────── 화면 개편 · 오늘 ─────────────────────────
def begin(app, mode="strength", lift="squat", st=None, v=4, **ctx):
    """그 종목 하나만 고르고 시작"""
    if ctx: app.new_context(**ctx)
    p = app.open("2026-10-07", st or state()); app.readiness(v)
    for k in ["squat", "bench", "deadlift"]:
        app.pick(k, mode if k == lift else "")
    app.start_workout()
    return p

def test_question_back_and_change(app):
    app.motion()
    p = app.open("2026-10-07", state())
    check(p.locator('[data-go="qback"]').count() == 0, "첫 질문에 이전 버튼이 있음")
    p.click('[data-q="sleepDur"][data-v="2"]'); p.wait_for_selector('[data-q="sleepQual"]'); app.settle()
    app._press('[data-go="qback"]')
    check(p.get_attribute('[data-q="sleepDur"][data-v="2"]', "aria-pressed") == "true", "되돌아가면 고른 답이 표시되지 않음")
    p.click('[data-q="sleepDur"][data-v="5"]'); p.wait_for_selector('[data-q="sleepQual"]')
    check(app.stored()["draft"]["readiness"]["sleepDur"] == 5, "고친 답이 저장되지 않음")

def test_warmup_is_not_recorded(app):
    p = begin(app)
    app._press('[data-go="warm"]')
    check("1:30" in p.inner_text("#warmRest") and p.locator('[data-go="restgo"]').count() == 0, "워밍업 뒤에 휴식 화면이 막아섬")
    app.order(); check("0 / " in p.inner_text("#progress"), "워밍업이 세트 수에 들어감")
    app.save(); check(len(app.stored()["sessions"]) == 0, "워밍업만 했는데 저장됨")

def test_backoff_drop_offers_stop(app):
    p = begin(app, "volume"); app.log_top("squat", 8); app.log_back("squat", 0, 8); app.log_back("squat", 1, 6)
    check("여기서 종료" in p.inner_text("#p-today") and "8회에서 6회로" in p.inner_text("#p-today"), "20% 넘게 떨어졌는데 종료를 권하지 않음")
    app._press('[data-go="endlift"]')
    check("스쿼트" not in p.inner_text("#p-today .lift"), "종료 후 다음 운동으로 넘어가지 않음")
    app.save(); check(app.stored()["sessions"][-1]["lifts"]["squat"]["backReps"] == [8, 6], "종료한 종목의 백오프가 틀림")

def test_backoff_drop_one_more(app):
    p = begin(app, "volume"); app.log_top("squat", 8); app.log_back("squat", 0, 8); app.log_back("squat", 1, 6)
    app._press('[data-go="onemore"]')
    check(p.locator('[data-go="restgo"]').count() == 1, "한 세트 더를 골랐는데 휴식으로 가지 않음")
    app.log_back("squat", 2, 6); check(app.stored()["draft"]["log"]["squat"]["back"] == [8, 6, 6], "한 세트 더 한 기록이 틀림")

def test_change_mode_asks_when_sets_logged(app):
    p = begin(app); app.log_top("squat", 3); app.order(); app.view("pick")
    p.click('[data-pick="squat"][data-m="volume"]'); p.wait_for_timeout(60)
    check(p.locator("#changeConfirm").count() == 1 and "1세트" in p.inner_text("#changeConfirm"), "기록한 세트가 있는데 묻지 않고 모드를 바꿈")
    p.click("#changeNo"); p.wait_for_timeout(60); d = app.stored()["draft"]
    check(d["picked"]["squat"] == "strength" and d["log"]["squat"]["reps"] == 3, "취소했는데 바뀜")
    p.click('[data-pick="squat"][data-m="volume"]'); p.click("#changeYes"); p.wait_for_timeout(60); d = app.stored()["draft"]
    check(d["picked"]["squat"] == "volume" and "squat" not in d["log"], "바꾼 뒤 예전 모드의 기록이 남음")

def test_prev_set_edits_top_and_keeps_backoffs(app):
    app.motion()
    p = begin(app); app.log_top("squat", 3, 2); app.log_back("squat", 0, 3); app.log_back("squat", 1, 3)
    app._press('[data-go="restgo"]')
    for _ in range(3): app._press('[data-go="prev"]')     # 백오프 2 → 1 → 탑세트
    check(p.inner_text('[data-stepv="reps"]') == "3" and p.get_attribute('[data-rir="2"]', "aria-pressed") == "true", "탑세트 고치기 화면이 아님")
    app.step("reps", 4); p.click('[data-rir="1"]'); app._press('[data-go="editok"]')
    lg = app.stored()["draft"]["log"]["squat"]
    check([lg["reps"], lg["rir"], lg["back"]] == [4, 1, [3, 3]], f"탑세트를 고치니 백오프가 바뀜: {lg}")

def test_prev_set_edits_and_deletes_backoff(app):
    p = begin(app); app.log_top("squat", 3, 2); app.log_back("squat", 0, 3); app.log_back("squat", 1, 3)
    app._press('[data-go="restgo"]'); app._press('[data-go="prev"]')
    app.step("edit", 4); app._press('[data-go="editok"]')
    check(app.stored()["draft"]["log"]["squat"]["back"] == [3, 4], "마지막 백오프가 고쳐지지 않음")
    app._press('[data-go="prev"]'); app._press('[data-go="delback"]')
    check(app.stored()["draft"]["log"]["squat"]["back"] == [3], "백오프가 지워지지 않음")

def test_rest_ends_and_moves_on(app):
    app.motion()
    p = begin(app); app.log_top("squat", 3)
    check(p.inner_text("#restBig") == "3:00" and "스쿼트 백오프" in p.inner_text("#p-today"), "휴식 화면에 시간·다음 세트가 없음")
    app._press('[data-go="rest30"]'); check(p.inner_text("#restBig") == "3:30", "30초 더가 듣지 않음")
    app.tab("week"); check(p.locator("#rest").is_visible() and "백오프" in p.inner_text("#restLabel"), "다른 탭에 휴식 바가 없음")
    p.click("#rest"); p.wait_for_timeout(60); check(p.locator("#restBig").is_visible() and not p.locator("#rest").is_visible(), "휴식 바를 눌러도 휴식 화면으로 오지 않음")
    p.clock.set_fixed_time(datetime.fromisoformat("2026-10-07T12:03:31")); p.wait_for_timeout(700)
    check(p.inner_text("#restBig") == "시작", "휴식이 끝났는데 알리지 않음")
    p.wait_for_selector('[data-go="back"]', timeout=3000)

def test_rest_survives_reload_and_expires(app):
    p = begin(app); app.log_top("squat", 3)
    p.clock.set_fixed_time(datetime.fromisoformat("2026-10-07T12:01:00")); app.reload()
    check(p.inner_text("#restBig") == "2:00", "새로고침하면 휴식이 이어지지 않음")
    p.clock.set_fixed_time(datetime.fromisoformat("2026-10-07T12:20:00")); app.reload()
    check(p.locator('[data-go="back"]').count() == 1, "휴식이 끝난 뒤 다시 열면 다음 세트가 아님")

def test_reload_returns_to_same_screen(app):
    p = begin(app); app._press('[data-go="warm"]'); kg = p.inner_text("#kgNow"); app.reload()
    check(p.inner_text("#kgNow") == kg and p.locator('[data-go="warm"]').count() == 1, "워밍업 위치가 이어지지 않음")
    app.open_log("squat", 4); p.click('[data-rir="1"]'); app.reload()
    check(p.inner_text('[data-stepv="reps"]') == "4" and p.get_attribute('[data-rir="1"]', "aria-pressed") == "true", "적던 반복·여유가 이어지지 않음")
    app._press('[data-go="log"]'); app.reload()
    check(p.locator("[data-q]").count() == 0 and p.locator("#restBig").count() == 1, "운동 중 새로고침하면 피로도 고정이 풀림")

def test_v18_draft_continues(app):
    d = old_draft(log={"squat": {"reps": 3, "rir": 2, "back": [3, "", 3]}}, focus="squat")
    p = app.open("2026-10-07", state(draft=d))
    check("백오프 3 /" in p.inner_text("#p-today"), f"예전 임시저장이 이어지지 않음: {p.inner_text('#p-today')[:80]}")
    d.pop("started"); d["log"] = {}
    p = app.open("2026-10-07", state(draft=d))
    check("워밍업" in p.inner_text("#p-today") and app.page.locator("[data-q]").count() == 0, "started 없는 예전 임시저장이 운동 중으로 열리지 않음")

def test_double_tap_records_once(app):
    p = begin(app); app.log_top("squat", 3); app._press('[data-go="restgo"]')
    p.wait_for_timeout(320); p.locator('[data-go="back"]').dblclick(); p.wait_for_timeout(400)
    check(app.stored()["draft"]["log"]["squat"]["back"] == [3], f"두 번 누르니 두 번 기록됨: {app.stored()['draft']['log']}")
    check(p.locator("#restBig").count() == 1, "두 번째 누름이 휴식을 건너뜀")

def test_light_sets_count_only_when_done(app):
    p = begin(app, "light"); app.save()
    check(len(app.stored()["sessions"]) == 0, "경량 세트를 안 했는데 저장됨")
    app.settle(); app.top("squat"); app._press('[data-go="light"]'); app.save()
    check(app.stored()["sessions"][-1]["lifts"]["squat"]["setsDone"] == 1, "완료한 경량 세트 수가 틀림")

def test_acc_sets_and_progress(app):
    app.motion()
    hist = [sess("a", "2026-10-01", {}, [{"name": "바벨 로우", "group": "back", "sets": [{"w": 40, "r": 12}] * 3}])]
    p = begin(app, lift="bench", st=state(sessions=hist)); app.focus("acc:0")
    check(p.input_value("[data-aw='0'][data-s='0']") == "42.5" and "42.5 kg" in p.inner_text(".note"), "모든 세트 12회 뒤 +2.5 kg을 제안하지 않음")
    p.fill("[data-ar='0'][data-s='0']", ""); app._press(".cta[data-adone]")
    check("반복수를 넣으세요" in p.inner_text("#toast"), "반복 없이 세트가 완료됨")
    p.fill("[data-ar='0'][data-s='0']", "9"); app._press(".cta[data-adone]")
    check(p.inner_text("#restBig") == "1:30", "보조운동 휴식이 90초가 아님")
    app.save(); a = app.stored()["sessions"][-1]["acc"]
    check(a == [{"name": "바벨 로우", "group": "back", "sets": [{"w": 42.5, "r": 9}]}], f"완료한 세트만 저장되지 않음: {a}")

def test_today_fits_small_phone(app):
    p = begin(app, viewport={"width": 375, "height": 667})
    def fits(name):
        o = p.evaluate("[document.documentElement.scrollWidth - innerWidth, document.documentElement.scrollHeight - innerHeight]")
        check(o[0] <= 0 and o[1] <= 0, f"{name} 화면이 375×667에서 넘침: {o}")
    fits("워밍업"); app.top("squat"); fits("탑세트"); app._press('[data-go="top"]'); fits("입력")
    p.click('[data-rir="2"]'); app._press('[data-go="log"]'); fits("휴식"); app._press('[data-go="restgo"]'); fits("백오프")
    p = app.open("2026-10-07", state()); fits("질문"); app.readiness(4); app.pick("deadlift", "strength"); p.wait_for_timeout(900); fits("종목")

def test_phone_back_closes_detail(app):
    p = app.open("2026-10-07", state()); app.tab("set"); app.view("rm")
    p.go_back(); app.settle()
    check(p.locator('#p-set [data-view="rm"]').count() == 1, "뒤로 가기로 상세가 닫히지 않음")

# ───────────────────────── 화면 개편 · 기록 · 주간 · 설정 ─────────────────────────
def test_calendar_day_shows_all_sessions_and_clash(app):
    ss = [sess("a", "2026-10-05", {"deadlift": lift(145, 3, 2)}), sess("b", "2026-10-06", {"squat": lift(120, 3, 2)}, tier="green"), sess("c", "2026-10-06", {"bench": lift(85, 3, 2)})]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("log")
    check(p.locator("#sc-b").count() == 1 and p.locator("#sc-c").count() == 1, "하루 두 세션이 모두 보이지 않음")
    check("하루 전 데드리프트와 겹침" in p.inner_text(".sheet"), "하루 전 겹침 안내가 없음")
    check(p.locator(".cday.clash").count() == 2, "달력에 겹침 표시가 없음")
    p.click('[data-day="2026-10-05"]'); p.wait_for_timeout(60)
    check(p.locator("#sc-a").count() == 1 and "다음 날 스쿼트와 겹침" in p.inner_text(".sheet"), "고른 날의 기록이 아님")

def test_calendar_empty_month_and_six_weeks(app):
    p = app.open("2026-08-31", state(sessions=[sess("a", "2026-06-30", {"squat": lift(120, 3, 2)})])); app.tab("log")
    check(p.inner_text(".view h1") == "6월", "가장 최근 기록의 달로 열리지 않음")
    p.click('[data-cal="1"]'); p.wait_for_timeout(60)
    check(p.inner_text(".view h1") == "7월" and "기록 없음" in p.inner_text(".sheet"), "기록이 없는 달이 비어 보이지 않음")
    p.click('[data-cal="1"]'); p.wait_for_timeout(60)
    check(p.locator(".cal .d").count() == 31 and p.locator('[data-cal="1"]').is_disabled(), "여섯 줄이 되는 달(8월)이 틀림")

def test_edit_asks_before_leaving(app):
    app.motion()
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 2)})])); app.edit_session("a")
    p.click("[data-close]"); app.settle(); check(p.locator("#leaveConfirm").count() == 0, "고친 것이 없는데 물음")
    p.click('[data-edit="a"]'); app.settle(); p.fill("[data-ef='reps']", "5"); p.click("[data-close]"); p.wait_for_timeout(80)
    check(p.locator("#leaveConfirm").count() == 1, "고치던 중인데 묻지 않고 닫힘")
    p.click("#leaveNo"); p.wait_for_timeout(60); check(p.input_value("[data-ef='reps']") == "5", "계속 수정인데 값이 사라짐")
    app.page.click('[data-tab="week"]'); p.wait_for_timeout(80); p.click("#leaveYes"); p.wait_for_timeout(80)
    check(p.locator("#p-week").is_visible() and app.stored()["sessions"][0]["lifts"]["squat"]["reps"] == 3, "버리기인데 저장되거나 탭이 바뀌지 않음")

def test_deload_on_and_cancel(app):
    p = app.open("2026-10-07", state(anchor="2026-09-07")); t = app.week_text()
    check("4주 완료" in t and p.locator("[data-warn='block']").count() == 1, f"4주를 마쳤는데 알리지 않음: {t}")
    app.view("block"); p.click("#deloadOn"); p.wait_for_timeout(80)
    check(app.stored()["config"]["deloadWeek"] == "2026-10-05" and "디로드" in p.inner_text(".blkn"), "디로드로 바뀌지 않음")
    p.click("#deloadCancel"); p.wait_for_timeout(80); check(app.stored()["config"]["deloadWeek"] is None, "디로드가 취소되지 않음")
    p.click("#blockRestart"); p.wait_for_timeout(80); c = app.stored()["config"]
    check(c["cycle"] == 2 and c["deloadAnchor"] == "2026-10-05", f"새 블록이 시작되지 않음: {c}")

def test_deload_halves_backoff(app):
    n = {}
    for dl in (None, "2026-10-05"):
        p = begin(app, st=state(anchor="2026-09-07", deload_week=dl), v=5); app.log_top("squat", 3); app._press('[data-go="restgo"]')
        n[dl] = int(p.inner_text(".head .r").split("/")[1])
    check(n["2026-10-05"] == (n[None] + 1) // 2 or n["2026-10-05"] == n[None] // 2, f"디로드 주 백오프가 절반이 아님: {n}")

def test_week_row_opens_sets_view(app):
    p = app.open("2026-10-07", warn_state()); app.tab("week"); p.click('[data-sets="deadlift"]'); p.wait_for_timeout(80)
    check(p.locator(".wbars").is_visible() and "데드리프트" in p.inner_text(".view h1"), "3대 줄이 그 종목의 세트 그림으로 가지 않음")

def test_settings_rm_stepper(app):
    p = app.open("2026-10-07", state()); app.tab("set"); app.view("rm")
    p.click('[data-rmstep="squat"][data-d="1"]'); p.click('[data-rmstep="bench"][data-d="-1"]'); p.wait_for_timeout(60)
    c = app.stored()["config"]["oneRM"]
    check(c == {"squat": 142.5, "bench": 97.5, "deadlift": 170} and p.input_value('[data-rm="squat"]') == "142.5", f"−/+가 2.5 kg이 아님: {c}")

def test_restore_rejects_bad_and_escapes(app):
    p = app.open("2026-10-07", state(sessions=[sess("a", "2026-10-05", {"squat": lift(120, 3, 2)})])); app.tab("set"); app.view("data")
    p.fill("#restoreIn", "{망가진"); p.click("#restoreCheck"); p.wait_for_timeout(80)
    check("읽을 수 없습니다" in p.inner_text("#restorePreview") and len(app.stored()["sessions"]) == 1, "잘못된 백업을 거부하지 않음")
    bad = state(sessions=[sess("x", "2026-09-01", {}, [{"name": '<img src=x onerror="window.hit=1">', "group": "back", "sets": [{"w": 1, "r": 1}]}])])
    app.back(); app.restore(bad); app.tab("log"); p.wait_for_timeout(100); app.tab("set"); app.view("lib")
    check(p.evaluate("window.hit") is None and p.locator("#app img").count() == 0, "백업 속 이름이 HTML로 실행됨")

# ───────────────────────── 화면 개편 · 검토에서 나온 문제 ─────────────────────────
def draft_acc(app): return app.stored()["draft"]["acc"]

def test_setdel_keeps_done_sets(app):
    acc = [{"name": "바벨 로우", "group": "back", "sets": [{"w": 40, "r": r, "done": r > 8} for r in (8, 9, 10)]}]
    p = app.open("2026-10-07", state(draft=old_draft(acc=acc))); app.focus("acc:0"); app._press('[data-go="setdel"]')
    check([x["r"] for x in draft_acc(app)[0]["sets"]] == [9, 10], f"세트 빼기가 완료한 세트를 지움: {draft_acc(app)}")

def test_clearing_acc_name_keeps_old_name(app):
    acc = [{"name": "바벨 로우", "group": "back", "sets": [{"w": 40, "r": 10, "done": True}, {"w": 40, "r": 10, "done": False}]}]
    p = app.open("2026-10-07", state(draft=old_draft(acc=acc))); app.focus("acc:0"); app.view("accedit")
    p.fill("[data-acc][data-f='name']", ""); p.dispatch_event("[data-acc][data-f='name']", "change"); app.back(); app.save()
    a = app.stored()["sessions"][-1]["acc"]
    check(len(a) == 1 and a[0]["name"] == "바벨 로우", f"이름을 지웠더니 완료한 세트가 저장되지 않음: {a}")

def test_logged_weight_survives_setting_change(app):
    p = begin(app); app.log_top("squat", 3); app.log_back("squat", 0, 3); w = app.stored()["draft"]["log"]["squat"]["rx"]["topWeight"]
    app.tab("set"); app.view("rm"); p.fill('[data-rm="squat"]', "200"); p.dispatch_event('[data-rm="squat"]', "change")
    app.tab("today"); app.save(); st = app.stored(); rec = st["sessions"][-1]["lifts"]["squat"]
    check(rec["weight"] == w and rec["backReps"] == [3], f"운동 중 1RM을 바꾸니 이미 든 무게가 바뀜: {w} → {rec['weight']}")
    check(st["config"]["oneRM"]["squat"] == 200, f"직접 넣은 1RM이 저장할 때 덮어써짐: {st['config']['oneRM']}")

def test_tier_fixed_after_start(app):
    hist = [sess(f"b{i}", f"2026-09-{21+i:02d}", {}, score=15) for i in range(6)]
    p = begin(app, st=state(sessions=hist), v=[4, 3, 3, 3, 4]); app.edit_session("b5")      # 17점: 기준선 15 → 양호, 기준선이 사라지면 보통
    p.click('[data-del="b5"]'); p.click("#delYes"); p.wait_for_timeout(80); app.tab("today"); app.log_top("squat", 3); app.save()
    check(app.stored()["sessions"][-1]["tier"] == "green", "운동 중 예전 기록을 지우니 오늘 등급이 바뀜")

def test_cancelled_acc_add_leaves_nothing(app):
    p = begin(app); app.log_top("squat", 3); n = len(draft_acc(app)); app.order(); app._press("#accAdd"); app.back()
    check(len(draft_acc(app)) == n, "운동 추가를 그만뒀는데 빈 운동이 남음")
    app.order(); app.back() if p.locator("[data-close]").count() else None
    check(p.locator('[data-go="back"]').count() == 1, "운동 추가를 그만둔 뒤 하던 세트로 돌아오지 않음")
    app.order(); app._press("#accAdd"); app.tab("week"); app.tab("today")
    check(len(draft_acc(app)) == n and p.locator('[data-go="back"]').count() == 1, "운동 추가 중 다른 탭에 다녀오면 빈 운동이 남음")

def test_editing_then_prev_keeps_change(app):
    p = begin(app); app.log_top("squat", 3, 2); app.log_back("squat", 0, 3); app.log_back("squat", 1, 3)
    app._press('[data-go="restgo"]'); app._press('[data-go="prev"]'); app.step("edit", 4); app._press('[data-go="prev"]')
    check(app.stored()["draft"]["log"]["squat"]["back"] == [3, 4], "고치다가 이전 세트를 누르면 고친 값이 사라짐")
    app.step("edit", 5); app.tab("week")
    check(app.stored()["draft"]["log"]["squat"]["back"] == [5, 4], "고치다가 다른 탭으로 가면 고친 값이 사라짐")

def test_acc_added_from_stop_screen_comes_next(app):
    p = begin(app, "volume"); app.log_top("squat", 8); app.log_back("squat", 0, 8); app.log_back("squat", 1, 6)
    add_acc(app, "케이블 컬"); app._press('[data-go="accok"]')
    check("케이블 컬" in p.inner_text("#p-today .lift"), "종료 화면에서 추가한 운동으로 가지 않음")

def test_light_has_warmup_and_prev(app):
    p = begin(app, "light"); app.focus("squat")
    check("워밍업" in p.inner_text(".head .r") and p.inner_text("#kgNow") == "20", "경량 모드에 워밍업이 없음")
    app._press('[data-go="skipwarm"]'); app._press('[data-go="prev"]')
    check("워밍업" in p.inner_text(".head .r"), "경량 첫 세트에서 이전 세트가 듣지 않음")
    app.top("squat"); app._press('[data-go="light"]'); app._press('[data-go="restgo"]'); app._press('[data-go="prev"]')
    check("경량 1 /" in p.inner_text(".head .r"), "경량에서 이전 세트로 돌아가지 않음")

def test_long_names_and_warnings_fit(app):
    app.new_context(viewport={"width": 375, "height": 667}); name = "인클라인 덤벨 원암 체스트 서포티드 로우 앤 플라이"
    acc = [{"name": name, "group": "back", "sets": [{"w": 40, "r": 10, "done": False}] * 2}]
    p = app.open("2026-10-07", state(draft=old_draft(acc=acc))); app.focus("acc:0"); app._press(".cta[data-adone]"); app.tab("week")
    check(p.locator("#rest").bounding_box()["height"] < 60, "휴식 바의 시간이 줄바꿈됨")
    p = app.open("2026-10-07", state()); app.readiness([4, 4, 1, 4, 4]); app.pick("squat", "strength"); app.pick("deadlift", "strength")
    o = p.evaluate("document.documentElement.scrollHeight - innerHeight")
    check(o <= 0, f"경고 두 개가 뜨면 종목 화면이 넘침: {o}")

def test_mode_change_keeps_touched_acc(app):
    p = begin(app); add_acc(app, "케이블 컬"); app._press('[data-go="accok"]'); app.pick("bench", "strength")
    check(any(a["name"] == "케이블 컬" for a in draft_acc(app)), "종목을 바꾸니 직접 추가한 보조운동이 사라짐")

def test_backup_bar_weight_is_number(app):
    bad = state(sessions=[]); bad["config"]["barKg"] = '20"><img src=x onerror="window.hit=1">'
    p = app.open("2026-10-07", state()); app.restore(bad); app.tab("set"); p.wait_for_timeout(60)
    app.view("bar"); p.wait_for_timeout(100)
    check(p.evaluate("window.hit") is None and p.input_value('[data-cfg="barKg"]') == "20", "백업의 바 무게가 HTML로 실행됨")

# ───────────────────────── 운동 중 자정을 넘김 ─────────────────────────
def at(app, when): app.page.clock.set_fixed_time(datetime.fromisoformat(when))

def test_workout_survives_midnight_reload(app):
    p = begin(app); at(app, "2026-10-07T23:50:00"); app.log_top("squat", 3); app.log_back("squat", 0, 3)
    at(app, "2026-10-08T00:20:00"); app.reload(); app.log_back("squat", 1, 3)
    at(app, "2026-10-08T00:40:00"); app.reload(); app.save(); ss = app.stored()["sessions"]
    check(len(ss) == 1 and ss[0]["lifts"]["squat"]["backReps"] == [3, 3], f"자정 뒤 다시 열면 하던 운동이 사라짐: {ss}")
    check(ss[0]["date"] == "2026-10-07", f"운동을 시작한 날짜로 저장되지 않음: {ss[0]['date']}")

def test_workout_open_past_midnight_keeps_start_date(app):
    p = begin(app); at(app, "2026-10-07T23:50:00"); app.log_top("squat", 3)
    at(app, "2026-10-08T00:10:00"); app.save()
    check(app.stored()["sessions"][0]["date"] == "2026-10-07", "앱을 켠 채 자정을 넘기면 다음 날 기록이 됨")

def test_old_format_draft_survives_midnight(app):
    ms = int(datetime(2026, 10, 7, 23, 50).timestamp() * 1000)
    st = state(draft=old_draft(log={"squat": {"reps": 3, "rir": 2, "back": [3]}})); st["updatedAt"] = ms
    p = app.open("2026-10-07", state()); p.evaluate("([k,v]) => localStorage.setItem(k, v)", [LS_KEY, json.dumps(st)])
    at(app, "2026-10-08T00:20:00"); app.reload(); app.save(); ss = app.stored()["sessions"]
    check(len(ss) == 1 and ss[0]["date"] == "2026-10-07", f"예전 형식 임시저장이 자정 뒤 사라짐: {ss}")

def test_abandoned_draft_is_not_carried_over(app):
    p = begin(app); at(app, "2026-10-07T20:00:00"); app.log_top("squat", 3)
    at(app, "2026-10-08T07:00:00"); app.reload()
    check(p.locator(".quest").count() == 1 and app.page.locator('[data-go="back"]').count() == 0, "전날 그만둔 운동이 다음 날 아침까지 이어짐")

def test_unstarted_answers_reset_next_day(app):
    p = app.open("2026-10-07", state()); at(app, "2026-10-07T23:50:00"); app.readiness(4)
    at(app, "2026-10-08T00:10:00"); app.reload()
    check(p.locator(".quest").count() == 1, "시작하지 않은 전날 답이 다음 날에 남음")

def test_deload_workout_past_sunday_midnight(app):
    p = begin(app, st=state(anchor="2026-09-07", deload_week="2026-10-05"))
    at(app, "2026-10-11T23:30:00"); app.reload()                       # 수요일에 시작한 것은 버려지고 일요일 밤에 새로 시작
    app.readiness(4)
    for k in ["squat", "bench", "deadlift"]: app.pick(k, "strength" if k == "squat" else "")
    app.start_workout(); app.log_top("squat", 3)
    at(app, "2026-10-11T23:50:00"); app.reload(); n = p.inner_text(".head .r")
    at(app, "2026-10-12T00:10:00"); app.reload(); m = p.inner_text(".head .r")
    check("백오프" in n and n == m, f"일요일 자정을 넘기니 디로드 처방이 바뀜: {n} → {m}")
    app.save(); r = app.stored()["sessions"][0]
    check(r["date"] == "2026-10-11" and r["deload"] is True, f"디로드 주 운동으로 저장되지 않음: {r['date']} {r['deload']}")

# ───────────────────────── 화면 개편 · 움직임 ─────────────────────────
def test_tap_during_motion_works(app):
    app.motion()
    p = app.open("2026-10-07", state()); app.tab("set")
    p.click('[data-view="rm"]'); p.wait_for_timeout(60)                 # 오른쪽에서 들어오는 중
    check(p.locator(".ghost").count() == 1, "전제: 움직이는 중이 아님")
    b = p.evaluate("(() => { document.getAnimations().forEach(a => a.pause()); const e = document.querySelector('[data-rmstep=squat][data-d=\"1\"]'), a = e.closest('.scr').getAnimations()[0], t = a.currentTime; a.currentTime = 99999; const r = e.getBoundingClientRect(); a.currentTime = t; document.getAnimations().forEach(a => a.play()); return [r.left + r.width/2, r.top + r.height/2]; })()")
    p.mouse.click(*b); p.wait_for_timeout(60)
    check(app.stored()["config"]["oneRM"]["squat"] == 142.5, "움직이는 중에 누른 버튼이 듣지 않음")
    check(p.locator(".ghost").count() == 0, "누른 뒤에도 옛 화면이 남음")

def test_reduced_motion_is_instant(app):
    p = begin(app, reduced_motion="reduce")
    app.top("squat"); app._press('[data-go="top"]')
    check(p.evaluate("document.getAnimations().filter(a => a.playState === 'running').length") == 0 and p.locator(".ghost,.result,.flash").count() == 0, "동작 줄이기인데 움직임이 있음")

def test_bars_grow_only_on_arrival(app):
    app.motion()
    ss = [sess("a", "2026-10-05", {"squat": lift(120, 3, 2, back=[3])})]
    p = app.open("2026-10-07", state(sessions=ss)); app.tab("week")
    run = "document.getAnimations().filter(a => a.effect.target.closest && a.effect.target.closest('.fill')).length"
    check(p.evaluate(run) > 0, "탭을 열 때 막대가 자라지 않음")
    p.wait_for_timeout(1300); app.view("block"); p.click("#deloadOn"); p.wait_for_timeout(60); app.back()
    check(p.evaluate(run) == 0, "다시 그릴 때마다 막대가 또 자람")

def test_motion_leaves_right_numbers(app):
    app.motion()
    """숫자가 올라가는 움직임이 끝난 값과 바벨이 처방과 같아야 함"""
    p = begin(app); seen = []
    for _ in range(3):
        kg = p.inner_text("#kgNow"); app._press('[data-go="warm"]'); p.wait_for_timeout(900); seen.append(p.inner_text("#kgNow"))
        check(p.get_attribute(".barbell", "data-w") == seen[-1], f"바벨 그림과 숫자가 다름: {seen}")
    app._press('[data-go="skipwarm"]') if p.locator('[data-go="skipwarm"]').count() else None
    p.wait_for_timeout(900); check(p.inner_text("#kgNow") == "117.5" or p.inner_text("#kgNow") == "120", f"탑세트 무게가 틀림: {p.inner_text('#kgNow')}")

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
