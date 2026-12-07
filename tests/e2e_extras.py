"""Présentation (L) et sommaire (O)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
d = pymupdf.open()
for i in range(4): d.new_page().insert_text((72, 100), f"Page {i+1}", fontsize=20)
d.set_toc([[1, "Intro", 1], [2, "Détail", 2], [1, "Fin", 4]]); d.save(f'{DOCS}/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 850}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.goto(B); fresh(); open_doc(pg); pg.wait_for_timeout(800)
    pg.mouse.move(600, 400); pg.keyboard.press('o'); pg.wait_for_selector('#tocPop .toc-item')
    items = pg.evaluate("[...document.querySelectorAll('#tocPop .toc-item')].map(e => e.textContent)"); print(items); assert len(items) == 3
    pg.locator('#tocPop .toc-item').nth(2).click(); pg.wait_for_timeout(500)
    assert pg.evaluate("curPage") == 4 and pg.locator('#tocPop').count() == 0
    pg.keyboard.press('o'); pg.wait_for_selector('#tocPop'); pg.keyboard.press('Escape'); pg.wait_for_timeout(200); assert pg.locator('#tocPop').count() == 0
    # présentation
    z0 = pg.evaluate("SCALE"); pg.evaluate("goToPage(1)"); pg.wait_for_timeout(300)
    pg.keyboard.press('l'); pg.wait_for_function("document.body.classList.contains('presenting')"); pg.wait_for_timeout(900)
    assert not pg.locator('.topbar').is_visible()
    pg.keyboard.press('ArrowRight'); pg.wait_for_timeout(400); assert pg.evaluate("curPage") == 2, pg.evaluate("curPage")
    pg.keyboard.press('Space'); pg.wait_for_timeout(300); pg.keyboard.press('ArrowLeft'); pg.wait_for_timeout(300); assert pg.evaluate("curPage") == 2
    pg.mouse.click(900, 400); pg.wait_for_timeout(300); assert pg.evaluate("curPage") == 3
    pg.keyboard.press('x'); pg.wait_for_timeout(100); assert pg.evaluate("currentMode()") == 'select'
    pg.keyboard.press('Escape'); pg.wait_for_function("!document.body.classList.contains('presenting')"); pg.wait_for_timeout(800)
    assert pg.locator('.topbar').is_visible() and abs(pg.evaluate("SCALE") - z0) < 0.01, (z0, pg.evaluate("SCALE"))
    print('erreurs', errs); assert not errs; print('OK')
