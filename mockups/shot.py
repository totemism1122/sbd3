import pathlib, sys
from playwright.sync_api import sync_playwright
svg = pathlib.Path(sys.argv[1]).resolve()
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width":1060,"height":720}, device_scale_factor=2)
    p.set_content('<html><body style="margin:0">' + svg.read_text(encoding="utf-8") + '</body></html>'); p.wait_for_timeout(300)
    p.locator("svg").first.screenshot(path=str(svg.with_suffix(".png")), timeout=15000); b.close()
