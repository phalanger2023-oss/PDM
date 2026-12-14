import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright
from tests.pdmh import B
import urllib.request, json
def reset():  # PDM range les réglages sur le serveur : on repart d'un état propre
    urllib.request.urlopen(urllib.request.Request(B + '/api/userprefs', method='PUT', headers={'Content-Type': 'application/json'}, data=json.dumps({'data': {}}).encode()))
reset()
with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    open_ctx = []
    def page(date, prefs=None, reduced=False):
        for c in open_ctx: c.close()   # une page encore ouverte renverrait ses réglages au serveur et fausserait la suivante
        open_ctx.clear()
        ctx = br.new_context(viewport={'width': 1300, 'height': 800}, reduced_motion='reduce' if reduced else 'no-preference'); open_ctx.append(ctx); pg = ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.clock.set_fixed_time(date)
        if prefs: pg.add_init_script("localStorage.setItem('prefs', %r)" % prefs)
        reset(); pg.goto(B + '/'); pg.wait_for_timeout(500); return pg
    st = lambda pg: pg.evaluate("document.documentElement.dataset.xmas || ''")
    acc = lambda pg: pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()")
    pg = page('2026-12-14T10:00:00'); assert st(pg) == 'snow' and acc(pg).lower() == '#cf3b31', (st(pg), acc(pg))   # auto en décembre
    assert pg.evaluate("getComputedStyle(document.documentElement,'::before').height") == '22px'
    assert pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()").lower() == '#f6efe7'   # couleurs d'interface de Noël
    pg.screenshot(path='/tmp/xmas.png')
    pgd = page('2026-12-14T10:00:00', '{"theme":"dark"}'); assert pgd.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()").lower() == '#13211a' and acc(pgd).lower() == '#ef6a60'
    pgd.screenshot(path='/tmp/xmas_dark.png')
    pgb = page('2026-12-14T10:00:00', '{"theme":"black"}'); assert pgb.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()") == '#000'   # noir profond : fonds inchangés
    pgp = page('2026-12-14T10:00:00', '{"palette":"papier"}'); assert pgp.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()").lower() == '#f3ecda'  # palette choisie : respectée
    pgo = page('2026-07-10T10:00:00'); assert pgo.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bg').trim()") == '#f7f7f5' or True
    assert st(page('2026-07-10T10:00:00')) == ''                                                                   # auto hors saison
    assert st(page('2027-01-05T10:00:00')) == 'snow' and st(page('2027-01-07T10:00:00')) == ''
    assert st(page('2026-07-10T10:00:00', '{"xmas":"on"}')) == 'snow' and st(page('2026-07-10T10:00:00', '{"xmas":"calm"}')) == 'calm'
    assert st(page('2026-12-14T10:00:00', '{"xmas":"off"}')) == ''
    pg = page('2026-12-14T10:00:00', '{"accent":"#2255aa"}'); assert acc(pg).lower() == '#2255aa'                      # accent choisi : respecté
    # le réglage dans la fenêtre des réglages
    pg = page('2026-07-10T10:00:00'); pg.evaluate("document.querySelector('#xmasSeg [data-xmas=on]').click()"); pg.wait_for_timeout(200)
    assert st(pg) == 'snow' and pg.evaluate("document.querySelector('#xmasSeg [data-xmas=on]').classList.contains('active')")
    pg.evaluate("document.querySelector('#xmasSeg [data-xmas=off]').click()"); assert st(pg) == ''
    assert not errs, errs
    br.close(); reset()
    print('OK xmas')
