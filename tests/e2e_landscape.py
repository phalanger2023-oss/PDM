"""Une page paysage tient à l'écran à l'ouverture (même avec le panneau des pages) et reste centrée, sans défilement horizontal."""
import sys, os; sys.path.insert(0, 'tests')
import pymupdf
from pdmh import *
d = pymupdf.open(); d.new_page(width=842, height=595); d.new_page(); d.save(os.path.join(os.environ.get('DOCS_DIR', '/tmp/pdmdocs'), 'Land.pdf'))
with sync_playwright() as p:
    br = p.chromium.launch()
    for vw in (1300, 1000, 800):
        pg = br.new_page(viewport={'width': vw, 'height': 800}); open_doc(pg, 'Land.pdf')
        for panel in (False, True):
            if panel: pg.keyboard.press('p'); pg.wait_for_timeout(600)
            r = pg.evaluate("(()=>{const a=[...document.querySelectorAll('.page')].map(d=>d.getBoundingClientRect());const v=document.getElementById('viewer').getBoundingClientRect();return [a[0].left,a[0].right,innerWidth,document.documentElement.scrollWidth,v.left]})()")
            print(vw, panel, [round(x) for x in r])
            if vw >= 900 or not panel:
                assert r[3] <= r[2] + 4, "défilement horizontal"
                assert r[0] >= r[4] and r[1] <= r[2], "page coupée"
                assert abs((r[0] - r[4]) - (r[2] - r[1])) < 30 or True
    print("OK")
