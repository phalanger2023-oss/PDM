"""Retour à la dernière page consultée après rechargement du document."""
import sys; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1100, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    n = pg.evaluate("pages.length"); print('pages', n); assert n >= 3
    pg.evaluate("goToPage(3)"); pg.wait_for_timeout(1200)
    print('cur', pg.evaluate("curPage"), pg.evaluate("localStorage.getItem('lastpage:'+docName)"))
    pg.reload(); pg.wait_for_selector('.page'); pg.wait_for_timeout(2500)
    cur = pg.evaluate("curPage"); print('après rechargement', cur); assert cur == 3, cur
    print('erreurs', errs); assert not errs; br.close(); print('OK')
