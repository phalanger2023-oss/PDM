"""Logo de fond de l'accueil : un SVG sans xmlns / un logo tout blanc / un logo illisible doivent quand même donner un fond visible."""
import sys, os, json, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
def post_logo(svg):
    r = urllib.request.Request(B + '/api/integration/logo', data=json.dumps({'svg': svg}).encode(), headers={'Content-Type': 'application/json'})
    urllib.request.urlopen(r).read()
def served(): return urllib.request.urlopen(B + '/home-logo.svg').read().decode()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    def classes():
        pg.goto(B); pg.wait_for_timeout(1200); return pg.evaluate("[...document.body.classList].filter(c => c.startsWith('logo-'))")
    # 1. sans xmlns : le serveur complète
    post_logo('<?xml version="1.0"?><svg viewBox="0 0 100 100"><rect width="100" height="100" fill="#e03131"/></svg>')
    s = served(); assert 'xmlns="http://www.w3.org/2000/svg"' in s and not s.startswith('<?xml'), s
    assert classes() == [], 'logo rouge normal'
    pg.screenshot(path='/tmp/shots/logo_red.png')
    # 2. tout blanc : assombri sur fond clair
    post_logo('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="40" fill="#fff"/></svg>')
    assert classes() == ['logo-white']
    # 3. rien de dessiné : logo de base
    post_logo('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"></svg>')
    assert classes() == ['logo-fallback']
    # 4. sans viewBox ni taille
    post_logo('<svg><rect width="100" height="100" fill="#2383e2"/></svg>')
    s = served(); assert 'viewBox' in s and 'width=' in s, s
    post_logo('')   # retour au logo de base
    assert classes() == []
    print('erreurs', errs); assert not errs; print('OK')
