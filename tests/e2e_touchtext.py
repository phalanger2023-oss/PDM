"""Écran tactile : appui prolongé puis glisser = zone de texte de la taille tracée ; doigt qui bouge tout de suite = défilement, pas de zone."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1200, 'height': 900}, has_touch=True); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg); cdp = ctx.new_cdp_session(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()"); pg.wait_for_timeout(300)
    r = pg.locator('.page').first.bounding_box(); x, y = r['x'] + 120, r['y'] + 300
    tp = lambda t, pts: cdp.send('Input.dispatchTouchEvent', {'type': t, 'touchPoints': pts})
    # 1) appui long puis glisser
    tp('touchStart', [{'x': x, 'y': y}]); pg.wait_for_timeout(550)
    for k in range(1, 6): tp('touchMove', [{'x': x + 40 * k, 'y': y + 24 * k}]); pg.wait_for_timeout(30)
    print('bande visible', pg.locator('.rubber').count()); assert pg.locator('.rubber').count() == 1
    tp('touchEnd', []); pg.wait_for_timeout(400)
    d = pg.evaluate("(()=>{const t=textboxes[0];return t?[Math.round((t.x1-t.x0)*SCALE),Math.round((t.y1-t.y0)*SCALE)]:null})()"); print('zone', d)
    # même résultat qu'un glisser à la souris (200 x 96 pour ce tracé)
    assert d and abs(d[0] - 200) < 8 and 40 <= d[1] <= 130, d  # la hauteur dépend de la place restante en bas de la page
    assert pg.evaluate("textboxes.length") == 1 and pg.locator('.rubber').count() == 0
    # 2) doigt qui bouge avant la fin de l'appui : pas de zone
    pg.keyboard.press('Escape'); n = pg.evaluate("textboxes.length")
    tp('touchStart', [{'x': x + 300, 'y': y - 300}]); tp('touchMove', [{'x': x + 300, 'y': y - 340}]); pg.wait_for_timeout(600); tp('touchEnd', []); pg.wait_for_timeout(300)
    assert pg.evaluate("textboxes.length") == n, 'défilement : aucune zone'
    print('erreurs', errs); assert not errs; print('OK'); b.close()
