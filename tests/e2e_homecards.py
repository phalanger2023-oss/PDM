"""Accueil : tous les aperçus (récents et grille) ont la même taille, même avec un titre très long."""
import sys, os, pymupdf
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
for n, w, h in [('Très long nom de document qui dépasse largement la largeur de la carte.pdf', 300, 900), ('Paysage.pdf', 842, 595)]:
    d = pymupdf.open(); d.new_page(width=w, height=h); d.save('/tmp/pdmdocs/' + n)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); pg.wait_for_timeout(2500)
    sizes = pg.evaluate("[...document.querySelectorAll('.thumbwrap')].map(t => { const r = t.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })")
    print(set(map(tuple, sizes)), len(sizes))
    assert len(set(map(tuple, sizes))) == 1 and len(sizes) >= 4, sizes
    print('erreurs', errs); assert not errs; print('OK')
