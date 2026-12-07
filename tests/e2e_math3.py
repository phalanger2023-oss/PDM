"""Formules enchaînées (Maj+Entrée) : le « = » de la nouvelle formule est aligné sous celui de la précédente."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
d = pymupdf.open(); d.new_page().insert_text((72, 100), "Page 1", fontsize=20); d.save(f'{DOCS}/Test.pdf')
EQX = "(() => { const out = []; for (const el of document.querySelectorAll('.mathview svg')) { const u = [...el.querySelectorAll('path[data-c=\"3D\"]')][0]; out.push(u ? u.getBoundingClientRect().left : null); } return out; })()"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 850}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: print('LOG', m.text) if 'ALIGN' in m.text else None); pg.on('dialog', lambda d: d.accept())
    pg.goto(B); pg.evaluate("localStorage.removeItem('pdm.mathRecent')"); fresh(); open_doc(pg)
    pg.mouse.move(300, 200); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    pg.keyboard.type('x=1'); pg.keyboard.press('Shift+Enter'); pg.wait_for_function("textboxes.length == 2"); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(1000)
    pg.keyboard.type('xxxxxxxx+2=3'); pg.keyboard.press('Control+Enter'); pg.wait_for_function("document.getElementById('mathEd').hidden"); pg.wait_for_timeout(1500)
    print(pg.evaluate("[textboxes.length, document.querySelectorAll('.mathview').length, document.querySelectorAll('.mathview svg').length, [...document.querySelectorAll('.mathview')].map(e=>e.innerHTML.slice(0,60))]"))
    xs = pg.evaluate(EQX); print(xs); assert len(xs) == 2 and None not in xs and abs(xs[0] - xs[1]) < 1.5, xs
    x0 = pg.evaluate("textboxes.map(t => t.x0)"); print(x0); assert x0[0] > 64.2  # la 1re a été poussée vers la droite pour laisser la place à la 2e
    # option désactivée : pas d'alignement
    pg.evaluate("prefs.mathAlign = 'off'")
    pg.mouse.move(300, 500); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    pg.keyboard.type('x=1'); pg.keyboard.press('Shift+Enter'); pg.wait_for_function("textboxes.length == 4"); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(1000)
    pg.keyboard.type('xxxxxxxx+2=3'); pg.keyboard.press('Control+Enter'); pg.wait_for_function("document.getElementById('mathEd').hidden"); pg.wait_for_timeout(1500)
    xs = pg.evaluate(EQX); assert abs(xs[2] - xs[3]) > 10, xs
    print('erreurs', errs); assert not errs; print('OK')
