"""Réglage « Côte à côte » : en lecture normale (hors vue feuille), la feuille est à droite de sa page."""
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
    pg.goto(B); fresh(); pg.evaluate("localStorage.removeItem('pdm.prefs')"); open_doc(pg); pg.wait_for_timeout(500)
    pg.evaluate("prefs.sheetMode = 'side'; savePrefs()")
    pg.evaluate("addSheet(2, 'blank', 'side')"); pg.wait_for_timeout(2500)
    pg.evaluate("exitSheetView()"); pg.wait_for_timeout(800)
    # on recharge le document : plus de vue feuille, mais le réglage « côte à côte » s'applique
    pg.reload(); pg.wait_for_timeout(500); open_doc(pg); pg.wait_for_timeout(1500)
    r = pg.evaluate("pages.map((p,i)=>{const b=p.div.getBoundingClientRect(); return [i+1, Math.round(b.left), Math.round(b.top)]})"); print(r, pg.evaluate("document.body.className"))
    assert not pg.evaluate("!!sheetView")
    print(pg.evaluate("[prefs.sheetMode, JSON.stringify(docMeta.sheets), document.body.className, innerWidth]"))
    sh = [x for x in r if x[0] == 3][0]; par = [x for x in r if x[0] == 2][0]
    assert sh[1] > par[1] + 300 and abs(sh[2] - par[2]) < 3, r
    pg.evaluate("prefs.sheetMode = 'focus'; savePrefs(); applyPrefs()"); pg.wait_for_timeout(500)
    r2 = pg.evaluate("pages.map((p,i)=>{const b=p.div.getBoundingClientRect(); return [i+1, Math.round(b.left), Math.round(b.top)]})")
    assert r2[2][1] > r2[1][1] + 300 and abs(r2[2][2] - r2[1][2]) < 3, r2  # même avec « Feuille seule » : la feuille reste à droite en lecture normale
    print('erreurs', errs); assert not errs; print('OK')
