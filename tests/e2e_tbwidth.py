"""Zone de texte : Ctrl+Entrée fixe la largeur maximale à la largeur actuelle ; Maj+Entrée = nouvelle ligne sans toucher à la largeur."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open(); d.new_page().insert_text((72, 100), "Page 1", fontsize=20); d.save('/tmp/pdmdocs/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); fresh(); pg.evaluate("localStorage.removeItem('prefs')"); open_doc(pg); pg.wait_for_timeout(500)
    def newbox():
        pg.evaluate("createTextBox(0, 100, 200, 110, 205)"); pg.wait_for_timeout(300)
        return pg.evaluate("textboxes.length - 1")
    i = newbox(); assert pg.evaluate(f"textboxes[{i}].autow") is True
    pg.keyboard.type("Bonjour le monde"); pg.wait_for_timeout(200)
    w0 = pg.evaluate(f"textboxes[{i}].x1 - textboxes[{i}].x0"); assert w0 > 60, w0
    pg.keyboard.press('Shift+Enter'); pg.wait_for_timeout(200)
    assert pg.evaluate(f"textboxes[{i}].autow") is True, 'Maj+Entrée ne fige pas la largeur'
    assert pg.evaluate(f"readParas(boxEls.get(textboxes[{i}]).querySelector('.ed')).length") >= 1
    pg.keyboard.type("x"); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(300)
    w1 = pg.evaluate(f"textboxes[{i}].x1 - textboxes[{i}].x0"); assert pg.evaluate(f"textboxes[{i}].autow") is False
    pg.keyboard.type(" un texte beaucoup beaucoup plus long pour passer à la ligne automatiquement"); pg.wait_for_timeout(300)
    w2 = pg.evaluate(f"textboxes[{i}].x1 - textboxes[{i}].x0"); assert abs(w2 - w1) < 1, (w1, w2)
    assert pg.evaluate(f"boxEls.get(textboxes[{i}]).offsetHeight") > 3 * pg.evaluate("defaults.size"), 'le texte passe à la ligne'
    # Entrée simple : nouvelle ligne et largeur figée (comportement d'avant)
    j = newbox(); pg.keyboard.type("abc"); pg.keyboard.press('Enter'); assert pg.evaluate(f"textboxes[{j}].autow") is False
    print('erreurs', errs); assert not errs; print('OK')
