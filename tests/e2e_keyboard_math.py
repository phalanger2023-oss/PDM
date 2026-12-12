"""Éditeur de formules : la rangée des chiffres suit la disposition (français : - et _ ; belge : § et !)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open(); d.new_page().insert_text((72, 100), "Page 1", fontsize=20); d.save('/tmp/pdmdocs/Test.pdf')
KEY = """([code, key, shift]) => { const f = document.querySelector('#mathEd math-field'); const ev = new KeyboardEvent('keydown', { code, key, shiftKey: shift, bubbles: true, composed: true, cancelable: true }); f.dispatchEvent(ev); return ev.defaultPrevented; }"""
VAL = "document.querySelector('#mathEd math-field').value"
LAY = {'fr': {'KeyQ': 'a', 'KeyA': 'q', 'Digit6': '-', 'Digit8': '_'}, 'be': {'KeyQ': 'a', 'KeyA': 'q', 'Digit6': '§', 'Digit8': '!'}}
with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    for name, six, eight in (('fr', '-', '_'), ('be', '§', '!')):
        ctx = br.new_context(viewport={'width': 1366, 'height': 800})
        ctx.add_init_script("Object.defineProperty(navigator, 'keyboard', { value: { getLayoutMap: async () => new Map(%s) }, configurable: true });" % json.dumps(list(LAY[name].items())))
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(B); pg.evaluate("localStorage.clear()"); fresh(); pg.goto(B); open_doc(pg)
        pg.mouse.move(300, 200); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd math-field'); pg.wait_for_timeout(900)
        assert pg.evaluate("PDMKeys.layout()") == name
        # touche seule → chiffre (interceptée) ; Maj → caractère de la touche
        assert pg.evaluate(KEY, ['Digit6', six, False]) and pg.evaluate(KEY, ['Digit8', eight, False]); pg.wait_for_timeout(300)
        v = pg.evaluate(VAL); print(name, repr(v)); assert v.replace(' ', '').startswith('68'), v
        assert pg.evaluate(KEY, ['Digit6', '6', True]); pg.wait_for_timeout(300)
        v = pg.evaluate(VAL); assert (six in v) or (six == '§' and ('§' in v or '\\S' in v)), v
        ctx.close()
    print('erreurs', errs); assert not errs; print('OK'); br.close()
