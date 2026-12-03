"""Rotation d'une zone de texte et d'une forme avec la poignée ↻."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1400, 'height': 900}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()")
    r = pg.locator('.page').first.bounding_box()
    pg.mouse.click(r['x'] + 150, r['y'] + 300); pg.wait_for_timeout(250); pg.keyboard.type("Tourne moi"); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('input[value=select]').click()")
    pg.locator('.tb').first.click(position={'x': 5, 'y': 5}); pg.wait_for_timeout(200)
    k = pg.locator('.tb.selected .tb-rot').bounding_box(); box = pg.locator('.tb.selected').bounding_box()
    cx, cy = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    pg.mouse.move(k['x'] + 11, k['y'] + 11); pg.mouse.down(); pg.mouse.move(cx + 120, cy, steps=8); pg.mouse.up(); pg.wait_for_timeout(200)
    rot = pg.evaluate("textboxes[0].rot"); print('rot texte', rot); assert 80 <= rot <= 100
    assert 'rotate' in pg.evaluate("document.querySelector('.tb').style.transform")
    # double-clic : remise à plat
    pg.locator('.tb.selected .tb-rot').dblclick(); pg.wait_for_timeout(150); assert not pg.evaluate("textboxes[0].rot")
    # forme
    pg.evaluate("document.querySelector('input[value=shape]').click()"); pg.click('[data-kind=rect]')
    pg.mouse.move(r['x'] + 300, r['y'] + 500); pg.mouse.down(); pg.mouse.move(r['x'] + 420, r['y'] + 560, steps=4); pg.mouse.up(); pg.wait_for_timeout(250)
    k = pg.locator('.sh-rot').bounding_box(); cx, cy = r['x'] + 360, r['y'] + 530
    pg.mouse.move(k['x'] + 11, k['y'] + 11); pg.mouse.down(); pg.mouse.move(cx + 100, cy, steps=8, ); pg.mouse.up(); pg.wait_for_timeout(200)
    rs = pg.evaluate("shapes[0].rot"); print('rot forme', rs); assert 80 <= rs <= 100
    assert 'rotate' in (pg.evaluate("document.querySelector('.shape-layer .vis').getAttribute('transform')") or '')
    print('erreurs', errs); assert not errs; print('OK'); b.close()
