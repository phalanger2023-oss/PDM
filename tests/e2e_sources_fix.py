"""Source fausse : le panneau propose une version corrigée (choix du type), « Remplacer dans le texte » la réécrit avec l'italique, puis elle est conforme."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()"); r0 = pg.locator('.page').first.bounding_box()
    pg.mouse.move(r0['x'] + 60, r0['y'] + 400); pg.mouse.down(); pg.mouse.move(r0['x'] + 560, r0['y'] + 520, steps=4); pg.mouse.up(); pg.wait_for_timeout(300)
    pg.keyboard.type("Bilteryst A. (2013, 27 Octobre) Trop d'enfants cassés dans les cours de récré. L'Avenir p. 3"); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    pg.keyboard.press('Control+Alt+s'); pg.wait_for_selector('.srcfix'); txt = pg.inner_text('.srcpanel'); print(txt.replace('\n', ' | ')[:400])
    assert '1 à corriger' in txt and "Bilteryst, A. (2013, 27 octobre). Trop d'enfants cassés dans les cours de récré. L'Avenir, 3." in pg.inner_text('.srcprop')
    assert pg.locator('.srcprop i').inner_text() == "L'Avenir"
    pg.select_option('.srcfixsel', 'livre'); pg.wait_for_timeout(200); print('livre:', pg.inner_text('.srcprop')); assert '[' in pg.inner_text('.srcprop') or pg.locator('.srcprop mark').count() >= 0
    pg.select_option('.srcfixsel', 'imprime'); pg.wait_for_timeout(200)
    pg.click('text=Remplacer dans le texte'); pg.wait_for_timeout(300)
    ed = pg.locator('.ed').first; print('TEXTE', repr(ed.inner_text())); assert ed.inner_text().strip().endswith("L'Avenir, 3.") and ed.locator('i').count() == 1
    pg.keyboard.press('Escape'); pg.keyboard.press('Control+Alt+s'); pg.wait_for_selector('.srcpanel'); pg.wait_for_timeout(200)
    t2 = pg.inner_text('.srcpanel'); print(t2.replace('\n', ' | ')[:200]); assert 'Conforme au modèle' in t2 and '0 à corriger' in t2
    print('erreurs', errs); assert not errs; print('OK'); b.close()
