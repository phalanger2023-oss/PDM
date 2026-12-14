"""Feuille parallèle (mode côte à côte) : les pages portrait et paysage restent centrées sur le même axe."""
import sys, os; sys.path.insert(0, 'tests')
import pymupdf
from pdmh import *
D = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
d = pymupdf.open(); d.new_page(); d.new_page(width=842, height=595); d.new_page(); d.save(os.path.join(D, 'Test.pdf'))
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768})
    pg.goto(B); fresh(); pg.evaluate("localStorage.removeItem('pdm.prefs')"); open_doc(pg)
    pg.evaluate("prefs.sheetMode = 'side'; savePrefs()"); pg.evaluate("addSheet(2, 'blank', 'side')"); pg.wait_for_timeout(2500)
    pg.evaluate("exitSheetView()"); pg.wait_for_timeout(800)
    pg.reload(); pg.wait_for_timeout(500); open_doc(pg); pg.wait_for_timeout(1500)
    print(pg.evaluate("document.body.className"))
    c = pg.evaluate("pages.filter(p=>!p.div.classList.contains('sh-peek')).map(p=>{const r=p.div.getBoundingClientRect();return Math.round((r.left+r.right)/2)})"); print(c)
    assert pg.evaluate("document.body.classList.contains('sheet-inline')")
    assert max(c) - min(c) <= 2, 'pages non centrées entre elles'
    print("OK")
