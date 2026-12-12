"""Aide : légende des icônes construite à partir des vrais boutons."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); fresh(); open_doc(pg); pg.wait_for_timeout(500)
    pg.click('#moreBtn'); pg.click('#helpBtn'); pg.wait_for_selector('#help dl.legend', timeout=3000)
    n = pg.locator('#help dl.legend dt:not(.keyhead)').count(); txt = pg.locator('#help dl.legend').inner_text(); print(n)
    assert n >= 12 and 'Annuler' in txt and 'Formule' in txt and 'Miniatures' in txt, txt[:400]
    assert pg.locator('#help dl.legend dt svg use').count() == n
    print('erreurs', errs); assert not errs; print('OK')
