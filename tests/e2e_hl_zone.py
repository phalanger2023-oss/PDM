"""Surlignage : du texte d'une zone ajoutée peut être surligné ; sur écran tactile la sélection est surlignée sans relâcher de souris."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from pdmh import *
SEL = "(()=>{const e=document.querySelector('.tb .ed');const n=e.firstChild;const r=document.createRange();r.setStart(n,0);r.setEnd(n,6);const s=getSelection();s.removeAllRanges();s.addRange(r);})()"
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1400, 'height': 900}, has_touch=True); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e) + ' ' + str(getattr(e, 'stack', ''))[:400]))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()"); r = pg.locator('.page').first.bounding_box()
    pg.mouse.click(r['x'] + 120, r['y'] + 300); pg.wait_for_timeout(250); pg.keyboard.type("Surligner ce texte"); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelector('input[value=highlight]').click()"); pg.wait_for_timeout(200)
    # souris : sélection dans la zone puis relâchement
    pg.evaluate(SEL); pg.evaluate("document.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}))"); pg.wait_for_timeout(300)
    n = pg.evaluate("highlights.length"); print('surlignages (souris)', n); assert n == 1
    # tactile : sélection native puis pause
    pg.evaluate("document.dispatchEvent(new TouchEvent('touchstart',{touches:[]}))"); pg.evaluate(SEL); pg.wait_for_timeout(1500)
    n = pg.evaluate("highlights.length"); print('surlignages (tactile)', n); assert n == 2
    print('erreurs', errs); assert not errs; print('OK'); b.close()
