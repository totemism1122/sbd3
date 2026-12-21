import sys, time, json, subprocess, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tests"))
from e2e import App, state, pr_hist
from fx_variants import FX
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / "fx"; OUT.mkdir(exist_ok=True)
clips = []
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for i, (name, css, js) in enumerate(FX):
        ctx = b.new_context(viewport={"width": 390, "height": 720}, record_video_dir=str(OUT / f"raw{i}"), record_video_size={"width": 390, "height": 720})
        ctx.route("**/fonts.g*/**", lambda r: r.abort())
        a = App.__new__(App); a.ctx = ctx; a.page = ctx.new_page(); a.errors = []; a.page.set_default_timeout(4000)
        t0 = time.monotonic()
        p = a.open("2026-10-07", state(sessions=pr_hist()))
        a.readiness(5); a.start_workout(); a.pick("squat", "strength"); a.log_top("squat", 4)
        p.click("#restStop"); p.evaluate("window.scrollTo(0,0)")
        if css: p.add_style_tag(content=css)
        if js:
            p.evaluate("""js => new MutationObserver((m, o) => { if(document.getElementById('prCard')){ o.disconnect(); (0, eval)(js); } })
                         .observe(document.body, {childList:true, subtree:true})""", js)
        p.wait_for_timeout(600)
        ts = time.monotonic() - t0
        p.click("#saveSession"); p.wait_for_timeout(2600)
        vid = p.video.path(); ctx.close()
        clips.append((name, vid, ts))
    b.close()
json.dump([(n, str(v), t) for n, v, t in clips], open(OUT / "clips.json", "w"), ensure_ascii=False)
print(clips)
