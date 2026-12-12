"""Réglages liés au compte : copiés sur le serveur, retrouvés sur un autre appareil."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import shutil
shutil.rmtree('/tmp/pdmdocs/.userprefs', ignore_errors=True)
with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    c1 = b.new_context(viewport={'width': 1366, 'height': 768}); pg = c1.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); pg.wait_for_timeout(1500)
    pg.evaluate("prefs.zoomOpen = 'fit'; prefs.textDef = {size: 22}; savePrefs()"); pg.wait_for_timeout(1800)
    got = pg.request.get(B + '/api/userprefs').json(); print(got)
    assert json.loads(got['data']['prefs'])['zoomOpen'] == 'fit'
    # autre appareil : navigateur vierge
    c2 = b.new_context(viewport={'width': 1366, 'height': 768}); pg2 = c2.new_page(); pg2.on('pageerror', lambda e: errs.append(str(e)))
    pg2.goto(B); pg2.wait_for_timeout(3000)
    v = pg2.evaluate("JSON.parse(localStorage.getItem('prefs') || '{}')"); print(v)
    assert v.get('zoomOpen') == 'fit' and v.get('textDef', {}).get('size') == 22
    assert pg2.evaluate("prefs.zoomOpen") == 'fit', 'réglage appliqué après rechargement'
    print('erreurs', errs); assert not errs; print('OK')
