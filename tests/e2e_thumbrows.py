"""Panneau des pages (P) : la miniature d'une feuille est à droite de celle de sa page ; la lecture normale aussi, même avec « Feuille seule »."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open()
for i in range(3): d.new_page().insert_text((72, 100), f"Page {i+1}", fontsize=20)
d.save('/tmp/pdmdocs/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); fresh(); pg.evaluate("localStorage.removeItem('prefs')"); open_doc(pg); pg.wait_for_timeout(500)
    assert pg.evaluate("prefs.sheetMode") == 'focus', 'réglage par défaut : feuille seule'
    pg.evaluate("addSheet(2, 'blank', 'focus')"); pg.wait_for_timeout(2500); pg.evaluate("exitSheetView()"); pg.wait_for_timeout(800)
    pg.reload(); pg.wait_for_timeout(500); open_doc(pg); pg.wait_for_timeout(1500)
    if pg.evaluate("$('thumbs').hidden"): pg.click('#thumbsBtn'); pg.wait_for_timeout(500)
    pg.wait_for_selector('.thumbw[data-n="3"]')
    R = lambda n: pg.evaluate(f"(() => {{ const r = document.querySelector('.thumbw[data-n=\"{n}\"] canvas').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width)]; }})()")
    r2, r3, r1 = R(2), R(3), R(1)
    print(r1, r2, r3)
    assert r3[0] > r2[0] + 20 and abs(r3[1] - r2[1]) < 12, 'miniature de la feuille à droite de sa page'
    assert r2[1] > r1[1] + 20, 'les autres pages restent en colonne'
    # lecture normale : la feuille est à droite aussi
    pos = pg.evaluate("pages.map((p,i)=>{const b=p.div.getBoundingClientRect(); return [i+1, Math.round(b.left), Math.round(b.top)]})")
    assert pos[2][1] > pos[1][1] + 300 and abs(pos[2][2] - pos[1][2]) < 3, pos
    print('erreurs', errs); assert not errs; print('OK')
