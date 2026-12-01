"""Alignement : Ctrl+clic pour grouper deux zones, clic droit = menu ; alignement sur l'entre-deux, répartition, Ctrl+Z."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()"); r = pg.locator('.page').first.bounding_box()
    def zone(x, y, w, h, txt):
        pg.mouse.move(r['x'] + x, r['y'] + y); pg.mouse.down(); pg.mouse.move(r['x'] + x + w, r['y'] + y + h, steps=4); pg.mouse.up(); pg.wait_for_timeout(250); pg.keyboard.type(txt); pg.keyboard.press('Escape'); pg.wait_for_timeout(250)
    zone(60, 500, 100, 40, 'AAA'); zone(450, 600, 100, 40, 'BBB'); zone(200, 700, 100, 40, 'CCC')
    pg.evaluate("document.querySelector('input[value=select]')?.click()"); pg.wait_for_timeout(200)
    geo = lambda: pg.evaluate("textboxes.filter(t=>!t.deleted).map(t=>[Math.round(t.x0*SCALE),Math.round(t.y0*SCALE),Math.round(t.x1*SCALE),Math.round(t.y1*SCALE)])")
    # trois éléments : répartir horizontalement (premier et dernier restent en place, espaces égaux)
    tb = pg.locator('.tb'); tb.nth(0).click(position={'x': 5, 'y': 5}); tb.nth(1).click(position={'x': 5, 'y': 5}, modifiers=['Control']); tb.nth(2).click(position={'x': 5, 'y': 5}, modifiers=['Control']); pg.wait_for_timeout(200)
    assert pg.evaluate("multi.length") == 3
    before = geo(); tb.nth(1).click(button='right', position={'x': 5, 'y': 5}); pg.wait_for_selector('.alignitem[data-how=hdist]'); pg.click('.alignitem[data-how=hdist]'); pg.wait_for_timeout(300)
    g = sorted(geo()); gaps = [g[i + 1][0] - g[i][2] for i in range(2)]; print('espaces', gaps, g)
    assert abs(gaps[0] - gaps[1]) <= 3 and g[0][0] == min(x[0] for x in before) and gaps[0] > 20
    pg.mouse.click(r['x'] + 700, r['y'] + 300); pg.wait_for_timeout(300)
    g0 = geo(); print(g0); assert len(g0) == 3
    tb = pg.locator('.tb'); tb.nth(0).click(position={'x': 5, 'y': 5}); tb.nth(1).click(position={'x': 5, 'y': 5}, modifiers=['Control']); pg.wait_for_timeout(200)
    assert pg.evaluate("multi.length") == 2, pg.evaluate("multi.length")
    tb.nth(1).click(button='right', position={'x': 5, 'y': 5}); pg.wait_for_selector('.alignmenu'); print(pg.inner_text('.alignmenu').replace('\n', ' | '))
    assert pg.evaluate("multi.length") == 2
    pg.click('.alignitem[data-how=hcenter]'); pg.wait_for_timeout(300)
    g1 = geo(); cx = lambda g: (g[0] + g[2]) / 2; print(g1)
    gl = (min(g0[0][0], g0[1][0]) + max(g0[0][2], g0[1][2])) / 2
    assert abs(cx(g1[0]) - gl) <= 3 and abs(cx(g1[1]) - gl) <= 3, (g1, gl)
    assert g1[0][1] == g0[0][1] and g1[1][1] == g0[1][1] and g1[2] == g0[2]  # l'axe vertical et le 3e élément ne bougent pas
    assert pg.evaluate("multi.length") == 2
    # haut
    pg.locator('.tb').nth(0).click(button='right', position={'x': 5, 'y': 5}); pg.click('.alignitem[data-how=top]'); pg.wait_for_timeout(300)
    g2 = geo(); assert g2[0][1] == g2[1][1] == g0[0][1], g2
    # Ctrl+Z annule le dernier alignement
    pg.keyboard.press('Escape'); pg.mouse.click(r['x'] + 30, r['y'] + 20); pg.wait_for_timeout(500); pg.keyboard.press('Control+z'); pg.wait_for_timeout(600)
    g3 = geo(); print('après Ctrl+Z', g3); assert g3[1][1] == g1[1][1]
    # autre page / clic droit loin du groupe : pas de menu d'alignement
    pg.mouse.click(r['x'] + 700, r['y'] + 300); pg.wait_for_timeout(200); tb.nth(0).click(position={'x': 5, 'y': 5}); tb.nth(1).click(position={'x': 5, 'y': 5}, modifiers=['Control'])
    pg.mouse.click(r['x'] + 600, r['y'] + 120, button='right'); pg.wait_for_timeout(300); assert pg.locator('.alignmenu').count() == 0
    print('erreurs', errs); assert not errs; print('OK'); b.close()
