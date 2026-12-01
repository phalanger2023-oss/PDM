"""Console, mode mémo : « / » comme séparateur, numéro choisi, confirmation avant d'écraser, déplacement d'une note."""
import sys, json; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg); pg.evaluate("localStorage.removeItem('ampl_cache_v1')")
    pg.keyboard.press('Control+Alt+k'); pg.wait_for_selector('[data-ampl] input')
    def cmd(t): pg.keyboard.type(t); pg.keyboard.press('Enter'); pg.wait_for_timeout(250)
    names = lambda: [(i['name'], i['text']) for i in json.loads(pg.evaluate("localStorage.getItem('ampl_cache_v1')") or '[]')]
    cmd('7274'); cmd('ajouter a / un'); cmd('ajouter b / deux'); assert names() == [('a', 'un'), ('b', 'deux')], names()
    cmd('ajouter 3 c / trois'); assert names()[2] == ('c', 'trois'), names()
    cmd('ajouter 9 z / non'); assert 'Numéro impossible' in pg.locator('[data-ampl]').inner_text() and len(names()) == 3
    cmd('ajouter 1 x / écrasé'); assert 'existe déjà' in pg.locator('[data-ampl]').inner_text(); cmd('n'); assert names()[0] == ('a', 'un'), 'refusé : inchangé'
    cmd('ajouter 1 x / écrasé'); cmd('o'); assert names()[0] == ('x', 'écrasé'), names()
    cmd('deplacer 3 1'); assert [n for n, _ in names()] == ['c', 'x', 'b'], names()
    cmd('ajouter longue'); pg.keyboard.type('ligne 1'); pg.keyboard.press('Enter'); pg.keyboard.type('ligne 2'); pg.keyboard.press('Enter'); cmd(''); assert names()[3] == ('longue', 'ligne 1\nligne 2'), names()
    cmd('aide'); t = pg.locator('[data-ampl]').inner_text(); assert 'deplacer A B' in t and 'ajouter N NOM / TEXTE' in t
    print('erreurs', errs); assert not errs; print('OK'); br.close()
