"""Cadre de sélection (Ctrl + glisser sur le vide) puis déplacement groupé de tous les éléments, comme Canva."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1400, 'height': 900}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()")
    r = pg.locator('.page').first.bounding_box()
    for i, (x, y) in enumerate([(100, 300), (100, 400)]):
        pg.mouse.click(r['x'] + x, r['y'] + y); pg.wait_for_timeout(250); pg.keyboard.type(f"Zone {i+1}")
    pg.evaluate("document.querySelector('input[value=shape]').click()"); pg.click('[data-kind=rect]')
    pg.mouse.move(r['x'] + 300, r['y'] + 300); pg.mouse.down(); pg.mouse.move(r['x'] + 380, r['y'] + 360, steps=4); pg.mouse.up(); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('input[value=select]').click()"); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    # cadre Ctrl + glisser autour des trois éléments
    pg.keyboard.down('Control'); pg.mouse.move(r['x'] + 40, r['y'] + 250); pg.mouse.down(); pg.mouse.move(r['x'] + 500, r['y'] + 480, steps=6); pg.mouse.up(); pg.keyboard.up('Control'); pg.wait_for_timeout(300)
    n = pg.evaluate("multi.length"); print('multi', n); assert n == 3
    before = pg.evaluate("[textboxes.map(t=>[t.x0,t.y0]), shapes.map(s=>[s.x0,s.y0])]")
    tb = pg.locator('.tb').first.bounding_box(); cx, cy = tb['x'] + 4, tb['y'] + tb['height'] / 2
    pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx + 60, cy + 45, steps=6); pg.mouse.up(); pg.wait_for_timeout(300)
    after = pg.evaluate("[textboxes.map(t=>[t.x0,t.y0]), shapes.map(s=>[s.x0,s.y0])]"); print(before, after)
    sc = pg.evaluate("SCALE")
    for a, c in zip(before[0] + before[1], after[0] + after[1]):
        assert abs((c[0] - a[0]) * sc - 60) < 2 and abs((c[1] - a[1]) * sc - 45) < 2, (a, c)
    assert pg.evaluate("multi.length") == 3, 'sélection conservée'
    print('erreurs', errs); assert not errs; print('OK'); b.close()
