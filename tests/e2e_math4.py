"""Chiffres sans Maj (AZERTY), exposants, menu en symboles, enchaînement automatique sur les feuilles."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open(); d.new_page().insert_text((72, 100), "Page 1", fontsize=20); d.save('/tmp/pdmdocs/Test.pdf')
KEY = """([code, key, shift]) => { const f = document.querySelector('#mathEd math-field'); const ta = f.shadowRoot ? (f.shadowRoot.querySelector('textarea') || f) : f;
  const ev = new KeyboardEvent('keydown', { code, key, shiftKey: shift, bubbles: true, composed: true, cancelable: true }); f.dispatchEvent(ev); return ev.defaultPrevented; }"""
VAL = "document.querySelector('#mathEd math-field').value"
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1366, 'height': 800}); errs = []
    ctx.add_init_script("Object.defineProperty(navigator, 'keyboard', { value: { getLayoutMap: async () => new Map([['KeyQ','a'],['KeyA','q'],['Digit6','-'],['Digit8','_']]) }, configurable: true });")  # clavier français
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.goto(B); pg.evaluate("localStorage.clear()"); fresh(); open_doc(pg)
    pg.mouse.move(300, 200); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    # AZERTY : touche « & » (Digit1) seule → 1 ; avec Maj (key = '1') → &
    assert pg.evaluate(KEY, ['Digit1', '&', False]); assert pg.evaluate(KEY, ['Digit2', 'é', False]); assert pg.evaluate(KEY, ['Digit5', '1', True]); pg.wait_for_timeout(300)
    v = pg.evaluate(VAL); print(repr(v)); assert v.startswith('12') and '(' in v, v
    # clavier non AZERTY (key = chiffre sans Maj) : on ne touche à rien
    assert not pg.evaluate(KEY, ['Digit1', '1', False])
    pg.evaluate("document.querySelector('#mathEd math-field').value = ''"); pg.keyboard.type('x^10'); pg.wait_for_timeout(300)
    assert pg.evaluate(VAL).replace(' ', '') == 'x^{10}', pg.evaluate(VAL)
    pg.keyboard.press('Space'); pg.keyboard.type('+1'); pg.wait_for_timeout(300); assert pg.evaluate(VAL).replace(' ', '') == 'x^{10}+1', pg.evaluate(VAL)
    # chips : vrais exposants
    assert pg.locator('#mathEd .me-chip sup').count() >= 3 and pg.locator('#mathEd .me-chip', has_text='x^{').count() == 0
    # plus de formules toutes faites dans le menu
    allchips = []
    for i in range(1, 7):
        pg.keyboard.press('Control+Alt+%d' % i); pg.wait_for_timeout(120); allchips += pg.evaluate("[...document.querySelectorAll('#mathEd .me-chip')].map(c => c.title)")
    assert not [c for c in allchips if '=' in c.replace('\\Rightarrow', '') and 'ce{' not in c and 'aligned' not in c and 'cases' not in c], [c for c in allchips if '=' in c]
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    # feuilles : les formules s'enchaînent seules
    pg.evaluate("addSheet(1, 'blank', 'focus')"); pg.wait_for_timeout(2500)
    sh = pg.evaluate("sheetsOf(1)[0]"); pg.evaluate("goToPage(%d)" % sh); pg.wait_for_timeout(800)
    pg.mouse.move(400, 300); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    pg.keyboard.type('a+b'); pg.keyboard.press('Enter'); pg.wait_for_function("textboxes.length == 2"); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
    pg.keyboard.type('c'); pg.keyboard.press('Enter'); pg.wait_for_function("textboxes.length == 3"); pg.wait_for_timeout(900)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(600)   # la 3e est vide : supprimée
    t = pg.evaluate("textboxes.filter(t => t.math && t.page == %d).map(t => [t.page, t.x0, t.y0, t.y1])" % sh); print(t)
    assert len(t) == 2 and t[0][0] == sh == t[1][0] and t[0][1] == t[1][1] and t[1][2] >= t[0][3], t
    # nouvelle formule sur la feuille : au bout de la liste, même si on a cliqué ailleurs
    pg.mouse.move(700, 700); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(700); pg.keyboard.type('z'); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(800)
    t = pg.evaluate("textboxes.filter(t => t.math && t.page == %d).map(t => [t.page, t.x0, t.y0, t.y1]).sort((a,b)=>a[2]-b[2])" % sh); assert len(t) == 3 and t[2][2] >= t[1][3] and t[2][1] == t[0][1], t
    print('erreurs', errs); assert not errs; print('OK')
