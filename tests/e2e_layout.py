"""Disposition « Photoshop » : outils à gauche (option du menu Plus), réglages en haut ; retour à la disposition normale."""
import sys; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 850}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    box = lambda: pg.evaluate("(()=>{const r=document.querySelector('.toolbar .modes').getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)]})()")
    top0 = box(); print('haut', top0); assert top0[2] > 150
    pg.click('#moreBtn'); pg.click('#layoutBtn'); pg.wait_for_timeout(400)
    r = box(); print('gauche', r); assert r[0] == 0 and r[2] <= 50 and r[3] > 250 and r[1] > 20
    assert pg.evaluate("document.querySelector('.toolbar .modes').getBoundingClientRect().right <= document.querySelector('.page').getBoundingClientRect().left")
    pg.screenshot(path='/tmp/layout_rail.png')
    # les outils fonctionnent : texte
    pg.click('.toolbar .modes label:nth-child(5)'); assert pg.evaluate("document.body.dataset.mode") == 'text'
    b = pg.locator('.page').first.bounding_box(); pg.mouse.move(b['x'] + 100, b['y'] + 650); pg.mouse.down(); pg.mouse.move(b['x'] + 300, b['y'] + 700, steps=4); pg.mouse.up(); pg.wait_for_timeout(300)
    assert pg.evaluate('textboxes.filter(t=>!t.deleted).length') == 1
    # les réglages de l'outil sont en haut (barre horizontale), pas sur le côté
    pg.click('.toolbar .modes label:nth-child(6)'); pg.wait_for_timeout(400)
    cb = pg.evaluate("(()=>{const c=[...document.querySelectorAll('.ctxbar:not(#findbar)')].find(x=>!x.hidden);const r=c.getBoundingClientRect();return [Math.round(r.left),Math.round(r.width),Math.round(r.height),getComputedStyle(c).position]})()"); print('réglages', cb)
    assert cb[0] == 0 and cb[1] > 1000 and cb[2] < 120 and cb[3] != 'fixed'
    assert pg.evaluate("document.querySelector('.page').getBoundingClientRect().left") > 48
    pg.click('.toolbar .modes label:nth-child(1)'); pg.wait_for_timeout(200)
    # miniatures décalées, et mémorisé au rechargement
    pg.keyboard.press('Escape'); pg.click('#thumbsBtn'); pg.wait_for_timeout(500)
    tl = pg.evaluate("Math.round(document.getElementById('thumbs').getBoundingClientRect().left)"); print('miniatures', tl); assert tl == 48
    open_doc(pg); r = box(); print('après rechargement', r); assert r[0] == 0
    pg.click('#moreBtn'); pg.click('#layoutBtn'); pg.wait_for_timeout(300); assert box()[2] > 150
    print('erreurs', errs); assert not errs; print('OK'); br.close()
