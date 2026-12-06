from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "tests/preview/index.html").as_uri()
OUT = ROOT / "artifacts"
OUT.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 960}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(HTML, wait_until="networkidle")
    assert page.locator(".asa-shell").is_visible()
    assert page.get_by_text("ANDRESSA SOUZA", exact=True).is_visible()
    finance = page.locator(".asa-nav-section").filter(has_text="FINANCEIRO")
    assert finance.locator("a").all_text_contents() == ["Recebimentos", "Contas a pagar"]
    assert page.get_by_text("Andressa Studio", exact=True).count() == 0
    assert not errors
    page.screenshot(path=str(OUT / "home-desktop.png"), full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    page.reload(wait_until="networkidle")
    overflow = page.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
    assert overflow <= 2, overflow
    assert page.locator(".asa-brand").is_visible()
    page.screenshot(path=str(OUT / "home-mobile.png"), full_page=True)
    browser.close()
print("BROWSER_PREVIEW_OK")
