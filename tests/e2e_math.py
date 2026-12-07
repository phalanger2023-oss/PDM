"""Formules : touche M, saisie visuelle (MathLive) et code (LaTeX), chimie \\ce, rendu vectoriel dans le PDF exporté, rechargement."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
def fresh_pdf():
    d = pymupdf.open()
    for i in range(1, 4):
        p = d.new_page(); p.insert_text((72, 100), f"Page {i}", fontsize=20)
    d.save(f'{DOCS}/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 850}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' and 'favicon' not in m.text else None)
    fresh_pdf(); fresh(); open_doc(pg)
    # M : nouvelle formule, éditeur visuel
    pg.mouse.move(400, 300); pg.keyboard.press('m')
    pg.wait_for_selector('#mathEd:not([hidden]) math-field', timeout=20000); pg.wait_for_timeout(500)
    assert pg.evaluate("textboxes.length") == 1 and pg.evaluate("textboxes[0].math") is True
    pg.keyboard.type('x^2'); pg.keyboard.press('ArrowRight'); pg.keyboard.type('+3/4'); pg.wait_for_timeout(300)
    v = pg.evaluate("document.querySelector('#mathEd math-field').value"); print('visuel', v)
    assert 'x^2' in v and 'frac' in v, v
    # Ctrl+E : bascule vers le code, même contenu
    pg.keyboard.press('Control+e'); pg.wait_for_selector('#mathEd .me-code:not([hidden])'); pg.wait_for_timeout(300)
    code = pg.input_value('#mathEd .me-code'); print('code', code); assert 'frac' in code
    # chimie en mode code
    pg.fill('#mathEd .me-code', '\\ce{2H2 + O2 -> 2H2O}'); pg.wait_for_timeout(800)
    assert pg.evaluate("textboxes[0].paras[0][0].t") == '\\ce{2H2 + O2 -> 2H2O}'
    assert pg.evaluate("!!document.querySelector('.tb.math .mathview svg')"), 'rendu chimie'
    # un gabarit en mode code
    pg.click('#mathEd .me-cat:has-text("Algèbre")'); pg.click('#mathEd .me-chip:has-text("Racines")'); pg.wait_for_timeout(500)
    assert 'sqrt' in pg.input_value('#mathEd .me-code')
    pg.fill('#mathEd .me-code', '\\ce{H2O} + \\frac{a}{b}'); pg.wait_for_timeout(600)
    # code invalide : message, pas de plantage
    pg.fill('#mathEd .me-code', '\\frac{a'); pg.wait_for_timeout(700)
    assert 'invalide' in pg.inner_text('#mathEd .me-preview') or pg.evaluate("document.querySelector('.mathview').classList.contains('bad')")
    pg.fill('#mathEd .me-code', '\\int_{0}^{1} x^{2}\\,dx = \\frac{1}{3}'); pg.wait_for_timeout(700)
    pg.keyboard.press('Escape'); pg.wait_for_function("document.getElementById('mathEd').hidden"); pg.wait_for_timeout(400)
    assert pg.evaluate("textboxes.length") == 1
    # export : la formule est dans le PDF (vectoriel), le code reste dans l'annotation
    with pg.expect_download() as dl: pg.click('#download')
    dl.value.save_as('/tmp/math-out.pdf')
    d = pymupdf.open('/tmp/math-out.pdf'); pg0 = d[0]; an = list(pg0.annots()); info = [(a.type[1], a.info.get('content'), a.rect) for a in an]; print('annots', info)
    assert len(an) == 1 and 'int' in info[0][1]
    pix = pg0.get_pixmap(dpi=150, clip=info[0][2]); dark = sum(1 for i in range(0, len(pix.samples), pix.n) if pix.samples[i] < 120)
    print('pixels sombres', dark); assert dark > 150, 'formule invisible dans le PDF'
    # rechargement : la formule revient, éditable
    pg.reload(); pg.wait_for_selector('.page', timeout=15000); pg.wait_for_timeout(2500)
    assert pg.evaluate("textboxes.filter(t => t.math).length") == 1, pg.evaluate("textboxes.length")
    assert pg.evaluate("!!document.querySelector('.tb.math .mathview svg')")
    # double-clic : rouvre l'éditeur ; formule vidée = supprimée
    pg.dblclick('.tb.math .mathview'); pg.wait_for_selector('#mathEd:not([hidden])', timeout=15000); pg.wait_for_timeout(800)
    mode = pg.evaluate("document.getElementById('mathEd').dataset.mode"); print('mode', mode)
    pg.keyboard.press('Control+a'); pg.keyboard.press('Delete'); pg.keyboard.press('Escape'); pg.wait_for_function("document.getElementById('mathEd').hidden"); pg.wait_for_timeout(400)
    assert pg.evaluate("textboxes.length") == 0
    print('erreurs', errs); assert not errs
    fresh_pdf(); print('OK')
