"""오늘의 3대 처방 — 회귀 테스트 (Playwright)

실행: python3 tests/e2e.py            # 전체
      python3 tests/e2e.py acc        # 이름에 'acc'가 들어간 테스트만
      RX_APP=site/index.html python3 tests/e2e.py   # 사이트 빌드 결과물 검증
각 테스트는 localStorage에 상태를 직접 주입하고 시계를 고정해 결정적으로 동작한다.
"""
import json, os, pathlib, sys, traceback
from datetime import datetime
from playwright.sync_api import sync_playwright

APP = (pathlib.Path(__file__).resolve().parent.parent / os.environ.get("RX_APP", "prescription.html")).as_uri()
LS_KEY = "rx3-state-v3"

def check(cond, msg):
    if not cond: raise AssertionError(msg)

def state(anchor="2026-10-05", deload_week=None, sessions=None, draft=None, rm=None, cycle=1):
    return {"v": 3, "updatedAt": 1,
            "config": {"barKg": 20, "oneRM": rm or {"squat": 140, "bench": 100, "deadlift": 170},
                       "deloadAnchor": anchor, "deloadWeek": deload_week, "cycle": cycle},
            "sessions": sessions or [], "draft": draft}

def sess(id, date, lifts, acc=None, tier="neutral", score=20):
    return {"id": id, "date": date, "tier": tier, "score": score, "acc": acc or [], "lifts": lifts}

def lift(weight, reps, rir, mode="strength", back=None, pct=85):
    return {"weight": weight, "reps": reps, "rir": rir, "mode": mode, "pct": pct, "backReps": back or [],
            "e1rm": round(weight * (1 + (reps + rir) / 30) * 10) / 10, "surplus": 0}

class App:
    def __init__(self, browser, tz=None, width=820):
        self.browser = browser
        self.ctx = browser.new_context(viewport={"width": width, "height": 950}, timezone_id=tz)
        self.ctx.route("**/fonts.googleapis.com/**", lambda r: r.abort())
        self.ctx.route("**/fonts.gstatic.com/**", lambda r: r.abort())
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(4000)
        self.errors = []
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

    def log_top(self, lift, reps):
        self.page.fill(f'[data-log="{lift}"][data-f="reps"]', str(reps))
        self.page.click(f'[data-apply="{lift}"]'); self.page.wait_for_timeout(60)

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
    check(p.locator("#cancelConfirm").is_visible(), "기록한 세트가 있는데 확인 없이 취소됨")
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

def main():
    names = [n for n in globals() if n.startswith("test_")]
    if len(sys.argv) > 1: names = [n for n in names if any(a in n for a in sys.argv[1:])]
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
