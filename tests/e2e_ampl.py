"""AMPL côté PDM : terminal caché, copie locale (pas de compte DeepWell en test), coller / frappe / fantôme dans une zone de texte."""
import sys; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("localStorage.removeItem('ampl_cache_v1')")
    pg.keyboard.press('Control+Alt+k'); pg.wait_for_selector('[data-ampl] input')
    def cmd(t): pg.keyboard.type(t); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    cmd('ajouter test | Salut le monde'); cmd('liste')
    assert 'test' in pg.locator('[data-ampl]').inner_text()
    pg.keyboard.press('Escape'); assert pg.locator('[data-ampl]').count() == 0
    # une zone de texte
    pg.evaluate("document.querySelector('input[value=text]').click()"); b = pg.locator('.page').first.bounding_box()
    pg.mouse.move(b['x'] + 150, b['y'] + 650); pg.mouse.down(); pg.mouse.move(b['x'] + 450, b['y'] + 720, steps=5); pg.mouse.up(); pg.wait_for_timeout(300)
    ed = pg.locator('.ed').first
    def rouvre(): pg.keyboard.press('Control+Alt+k'); pg.wait_for_selector('[data-ampl] input')
    rouvre(); cmd('coller 1'); pg.wait_for_timeout(200)
    assert 'Salut le monde' in ed.inner_text(), ed.inner_text()
    rouvre(); print('ACTIVE', pg.evaluate('document.activeElement.tagName+" "+document.activeElement.className'), pg.evaluate('document.querySelectorAll("[data-ampl]").length')); cmd('frappe 1 10'); pg.wait_for_timeout(1500)
    print('ED', repr(ed.inner_text()), 'TERM', repr(pg.locator('[data-ampl]').inner_text() if pg.locator('[data-ampl]').count() else None))
    assert ed.inner_text().count('Salut le monde') == 2
    rouvre(); cmd('fantome 1'); pg.keyboard.type('q' * 14); pg.wait_for_timeout(300)
    t = ed.inner_text(); assert t.count('Salut le monde') == 3 and 'qqq' not in t, t
    # raccourci direct Ctrl+Alt+1 (aucun terminal) : touches quelconques = lettres de la note
    ed.click(); pg.keyboard.press('End'); pg.keyboard.press('Control+Alt+1'); pg.wait_for_timeout(300)
    assert pg.locator('[data-ampl]').count() == 0
    pg.keyboard.type('w' * 14); pg.wait_for_timeout(300); t4 = ed.inner_text(); assert t4.count('Salut le monde') == 4 and 'www' not in t4, t4
    print('erreurs', errs); assert not errs; print('OK'); br.close()
