"""PDF mélangé portrait + paysage : toutes les pages partagent le même axe, et zoomé la vue s'ouvre sur cet axe (pages centrées à l'écran)."""
import sys, os; sys.path.insert(0, 'tests')
import pymupdf
from pdmh import *
d = pymupdf.open(); d.new_page(); d.new_page(width=842, height=595); d.new_page(); d.save(os.path.join(os.environ.get('DOCS_DIR', '/tmp/pdmdocs'), 'Mix.pdf'))
JS = "(()=>{const vc=((parseFloat(getComputedStyle(viewer).marginLeft)||0)+innerWidth)/2;return [vc,...[...document.querySelectorAll('.page')].map(d=>{const r=d.getBoundingClientRect();return (r.left+r.right)/2})]})()"
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 800}); open_doc(pg, 'Mix.pdf')
    pg.evaluate("setZoom(2.5)"); pg.wait_for_timeout(1500)
    c = pg.evaluate(JS); print('zoom', [round(x) for x in c])
    assert all(abs(x - c[1]) < 2 for x in c[1:]), 'axes différents'
    # réouverture au même zoom : la vue s'ouvre centrée
    pg.reload(); pg.wait_for_selector('.page'); pg.wait_for_timeout(1500)
    c = pg.evaluate(JS); print('réouvert', [round(x) for x in c], pg.evaluate("[scrollX, SCALE]"))
    assert abs(c[1] - c[0]) < 30, 'pas centré à l’écran'
    pg.click('#zoomIn'); pg.wait_for_timeout(1500); c = pg.evaluate(JS); print('+', [round(x) for x in c])
    assert all(abs(x - c[1]) < 2 for x in c[1:])
    pg.evaluate("setZoom(1.5)"); pg.wait_for_timeout(600)  # le zoom est un réglage mémorisé : on le remet pour les autres tests
    print("OK")
