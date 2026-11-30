"""Collage : pas de zone en double quand on colle dans une zone ; un élément copié se colle sous le curseur."""
import sys; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1300, 'height': 900}, permissions=['clipboard-read', 'clipboard-write']); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()"); b = pg.locator('.page').first.bounding_box()
    pg.mouse.move(b['x'] + 100, b['y'] + 650); pg.mouse.down(); pg.mouse.move(b['x'] + 300, b['y'] + 700, steps=4); pg.mouse.up(); pg.wait_for_timeout(300)
    pg.keyboard.type('Bonjour'); n0 = pg.evaluate('textboxes.filter(t=>!t.deleted).length'); print('zones', n0)
    # 1) coller du texte venu d'ailleurs pendant l'édition : aucune nouvelle zone
    pg.evaluate("navigator.clipboard.writeText('Texte externe')"); pg.keyboard.press('Control+v'); pg.wait_for_timeout(300)
    n1 = pg.evaluate('textboxes.filter(t=>!t.deleted).length'); print('après collage', n1, pg.locator('.ed').first.inner_text()); assert n1 == n0 and 'Texte externe' in pg.locator('.ed').first.inner_text()
    # 2) copier la zone (sortie d'édition) puis coller sous le curseur
    pg.keyboard.press('Escape'); pg.keyboard.press('Control+c'); pg.wait_for_timeout(200)
    pg.mouse.move(b['x'] + 500, b['y'] + 200); pg.mouse.move(b['x'] + 520, b['y'] + 220); pg.keyboard.press('Control+v'); pg.wait_for_timeout(400)
    boxes = pg.evaluate('textboxes.filter(t=>!t.deleted).map(t=>[t.page,Math.round(t.x0*SCALE),Math.round(t.y0*SCALE)])'); print(boxes)
    assert len(boxes) == n0 + 1
    nx, ny = boxes[-1][1], boxes[-1][2]; assert abs(nx - 520) <= 3 and abs(ny - 220) <= 3, (nx, ny)
    pg.mouse.move(b['x'] + 200, b['y'] + 300); pg.mouse.move(b['x'] + 210, b['y'] + 310); pg.keyboard.press('Control+v'); pg.wait_for_timeout(300)
    boxes = pg.evaluate('textboxes.filter(t=>!t.deleted).map(t=>[Math.round(t.x0*SCALE),Math.round(t.y0*SCALE)])'); print(boxes); assert abs(boxes[-1][0] - 210) <= 3
    print('erreurs', errs); assert not errs; print('OK'); br.close()
