"""Clic molette maintenu + glisser : la page se déplace (verticalement et, en zoom fort, horizontalement)."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1000, 'height': 700}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    r = pg.locator('.page').first.bounding_box(); y0 = pg.evaluate("scrollY")
    pg.mouse.move(r['x'] + 200, r['y'] + 300); pg.mouse.down(button='middle')
    assert pg.evaluate("document.body.classList.contains('panning')")
    pg.mouse.move(r['x'] + 200, r['y'] + 100, steps=5); pg.mouse.up(button='middle'); pg.wait_for_timeout(200)
    y1 = pg.evaluate("scrollY"); print('scrollY', y0, '->', y1); assert y1 - y0 > 150
    assert not pg.evaluate("document.body.classList.contains('panning')")
    # un clic molette sans glisser ne crée rien et ne gêne pas
    n = pg.evaluate("textboxes.length"); pg.mouse.click(r['x'] + 200, r['y'] + 400, button='middle'); assert pg.evaluate("textboxes.length") == n
    # zoom fort : déplacement horizontal
    pg.evaluate("document.getElementById('zoomIn').click()"); pg.evaluate("document.getElementById('zoomIn').click()"); pg.wait_for_timeout(800)
    x0 = pg.evaluate("scrollX"); pg.mouse.move(600, 300); pg.mouse.down(button='middle'); pg.mouse.move(400, 300, steps=5); pg.mouse.up(button='middle')
    x1 = pg.evaluate("scrollX"); print('scrollX', x0, '->', x1); assert x1 > x0
    print('erreurs', errs); assert not errs; print('OK'); b.close()
