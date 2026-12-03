"""Mode mémo : clic droit sur une zone (Ctrl+clic) → « Envoyer au terminal » ; les notes sont communes à tous les documents du compte."""
import sys, json, urllib.request; sys.path.insert(0, 'tests')
from pdmh import *
get = lambda: json.load(urllib.request.urlopen(B + '/api/copion'))['items']
put = lambda items: urllib.request.urlopen(urllib.request.Request(B + '/api/copion', data=json.dumps({'items': items}).encode(), method='PUT', headers={'Content-Type': 'application/json', 'X-DW': '1'}))
put([])
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg); pg.evaluate("localStorage.removeItem('ampl_cache_v1')")
    pg.evaluate("document.querySelector('input[value=text]').click()"); r = pg.locator('.page').first.bounding_box()
    pg.mouse.click(r['x'] + 120, r['y'] + 300); pg.wait_for_timeout(250); pg.keyboard.type("Texte à envoyer au terminal"); pg.keyboard.press('Escape')
    pg.evaluate("document.querySelector('input[value=select]').click()"); pg.wait_for_timeout(200)
    # hors mode mémo : pas de menu
    pg.locator('.tb').first.click(modifiers=['Control'], position={'x': 5, 'y': 5}); pg.locator('.tb').first.click(button='right', position={'x': 5, 'y': 5}); pg.wait_for_timeout(200)
    assert pg.locator('.alignmenu').count() == 0
    # mode mémo activé
    pg.keyboard.press('Escape'); pg.keyboard.press('Control+Alt+k'); pg.wait_for_selector('[data-ampl] input'); pg.keyboard.type('7274'); pg.keyboard.press('Enter'); pg.wait_for_timeout(250); pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    if not pg.evaluate("multi.length"): pg.locator('.tb').first.click(modifiers=['Control'], position={'x': 5, 'y': 5})
    pg.locator('.tb').first.click(button='right', position={'x': 5, 'y': 5}); pg.wait_for_timeout(250)
    assert pg.locator('.alignitem:has-text("Envoyer au terminal")').count() == 1
    pg.click('.alignitem:has-text("Envoyer au terminal")'); pg.wait_for_selector('[data-ampl] input'); pg.wait_for_timeout(300)
    assert 'Numéro de la note' in pg.locator('[data-ampl]').inner_text()
    pg.keyboard.type('4'); pg.keyboard.press('Enter'); pg.wait_for_timeout(700)
    it = get(); print([(i['name'], i['text'][:20]) for i in it]); assert len(it) == 4 and it[3]['text'].startswith('Texte à envoyer') and it[0].get('empty')
    # autre document : mêmes notes
    open_doc(pg, 'Multi.pdf')
    if not pg.locator('[data-ampl] input').count(): pg.keyboard.press('Control+Alt+k')
    pg.wait_for_selector('[data-ampl] input'); pg.keyboard.type('liste'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    assert '4. ' in pg.locator('[data-ampl]').inner_text()
    print('erreurs', errs); assert not errs; print('OK'); br.close()
put([])
