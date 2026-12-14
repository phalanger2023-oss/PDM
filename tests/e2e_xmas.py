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
    def page(date, prefs=None, reduced=False):
        ctx = br.new_context(viewport={'width': 1300, 'height': 800}, reduced_motion='reduce' if reduced else 'no-preference'); pg = ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.clock.set_fixed_time(date)
        if prefs: pg.add_init_script("localStorage.setItem('prefs', %r)" % prefs)
        reset(); pg.goto(B + '/'); pg.wait_for_timeout(500); return pg
    st = lambda pg: pg.evaluate("document.documentElement.dataset.xmas || ''")
    acc = lambda pg: pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()")
    pg = page('2026-12-14T10:00:00'); assert st(pg) == 'snow' and acc(pg).lower() == '#cf3b31', (st(pg), acc(pg))   # auto en décembre
    assert pg.evaluate("getComputedStyle(document.documentElement,'::before').height") == '22px'
    pg.screenshot(path='/tmp/xmas.png')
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
