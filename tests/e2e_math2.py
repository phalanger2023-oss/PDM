"""Formules : gabarits au clavier (Alt+chiffre), formule suivante (Maj+Entrée), formules récentes."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
d = pymupdf.open(); d.new_page().insert_text((72, 100), "Page 1", fontsize=20); d.save(f'{DOCS}/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 850}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.goto(B); pg.evaluate("localStorage.removeItem('pdm.mathRecent'); localStorage.removeItem('pdm.mathMode')"); fresh(); open_doc(pg)
    pg.mouse.move(300, 200); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    # Alt+1 : premier gabarit de « Base » (fraction), puis on le remplit
    pg.keyboard.press('Alt+1'); pg.wait_for_timeout(300)
    assert 'frac' in pg.evaluate("document.querySelector('#mathEd math-field').value")
    pg.keyboard.type('a'); pg.keyboard.press('Tab'); pg.keyboard.type('b'); pg.wait_for_timeout(300)
    assert pg.evaluate("document.querySelector('#mathEd math-field').value").replace(' ', '') == '\\frac{a}{b}', pg.evaluate("document.querySelector('#mathEd math-field').value")
    # Maj+Entrée : nouvelle formule dessous
    pg.keyboard.press("Shift+Enter"); pg.wait_for_timeout(1500)
    assert pg.evaluate("textboxes.length") == 2 and not pg.evaluate("document.getElementById('mathEd').hidden")
    t = pg.evaluate("textboxes.map(t => [t.y0, t.y1, t.x0])"); print(t); assert t[1][0] > t[0][1] - 1 and t[1][2] == t[0][2]
    pg.keyboard.type('x'); pg.keyboard.press('Control+Enter'); pg.wait_for_function("document.getElementById('mathEd').hidden"); pg.wait_for_timeout(500)
    # Récentes
    pg.mouse.move(300, 500); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    pg.keyboard.press('Control+Alt+7'); pg.wait_for_timeout(300)
    chips = pg.evaluate("[...document.querySelectorAll('#mathEd .me-chip')].map(c => c.title)"); print(chips); assert any('frac' in c for c in chips) and len(chips) == 2
    print('recent', pg.evaluate("localStorage.getItem('pdm.mathRecent')"))
    pg.keyboard.press('Alt+1'); pg.wait_for_timeout(300)
    v = pg.evaluate("document.querySelector('#mathEd math-field').value"); print(repr(v)); assert v.strip() == 'x'
    # Mes gabarits : ☆ garde la formule, Alt+1 la réinsère, clic droit la retire
    pg.keyboard.press('Control+Shift+S'); pg.wait_for_timeout(200)
    assert pg.evaluate("document.querySelector('#mathEd .me-star').textContent") == '★'
    pg.keyboard.press('Control+Alt+8'); pg.wait_for_timeout(300)
    assert pg.evaluate("[...document.querySelectorAll('#mathEd .me-chip')].map(c => c.title)") == ['x']
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    pg.mouse.move(300, 650); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    pg.keyboard.press('Control+Alt+8'); pg.wait_for_timeout(200); pg.keyboard.press('Alt+1'); pg.wait_for_timeout(300)
    assert pg.evaluate("document.querySelector('#mathEd math-field').value").strip() == 'x'
    pg.locator('#mathEd .me-chip').first.click(button='right'); pg.wait_for_timeout(200)
    assert pg.locator('#mathEd .me-chip').count() == 0 and pg.locator('#mathEd .me-none').count() == 1
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    # un « Maj+Entrée » sur une formule vide ne laisse pas de formule vide derrière
    pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.keyboard.press('Shift+Enter'); pg.wait_for_timeout(300); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    assert pg.evaluate("textboxes.filter(t => !plainOf(t.paras).trim()).length") == 0
    print('erreurs', errs); assert not errs; print('OK')
