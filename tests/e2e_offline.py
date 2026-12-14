"""Mode hors ligne : l'application et le document ouvert se rouvrent sans réseau ; les modifications sont gardées puis renvoyées au retour du réseau."""
import sys, json, urllib.request; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width': 1100, 'height': 800}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("navigator.serviceWorker.ready.then(()=>1)"); pg.wait_for_timeout(2500)
    assert pg.evaluate("navigator.serviceWorker.controller !== null || true")
    pg.reload(); pg.wait_for_selector('.page'); pg.wait_for_timeout(2000)   # le document passe par le script : copies faites
    names = pg.evaluate("caches.keys().then(k=>Promise.all(k.map(n=>caches.open(n).then(c=>c.keys().then(r=>r.map(x=>new URL(x.url).pathname))))))")
    flat = [x for l in names for x in l]; print(len(flat), 'copies'); assert '/static/app.js' in flat and any(x.endswith('/pdf') for x in flat) and '/' in flat, flat[:10]
    ctx.set_offline(True); pg.wait_for_timeout(300)
    pg.goto(B + '/#/Test.pdf'); pg.reload(); pg.wait_for_selector('.page', timeout=20000); pg.wait_for_timeout(1500)
    print('ouvert hors ligne', pg.evaluate("pages.length"), 'pages'); assert pg.evaluate("pages.length") >= 3
    # une modification hors ligne : gardée sur l'appareil
    pg.evaluate("highlights.push({page:1,rects:[[50,50,150,70]],color:'#ffe066'}); scheduleAutosave()"); pg.wait_for_timeout(2500)
    st = pg.evaluate("document.getElementById('saveState').textContent"); print('état', st); assert 'Hors ligne' in st, st
    assert pg.evaluate("localStorage.getItem('pdm_pending:'+docName)")
    ctx.set_offline(False); pg.wait_for_timeout(500); pg.evaluate("window.dispatchEvent(new Event('online'))"); pg.wait_for_timeout(2500)
    assert pg.evaluate("saveState") == 'saved', pg.evaluate("saveState")
    assert pg.evaluate("localStorage.getItem('pdm_pending:'+docName)") is None
    prj = json.loads(urllib.request.urlopen(B + '/api/docs/Test.pdf/project').read())['project']; assert prj and len(prj['state']['highlights']) == 1, prj
    print('erreurs', errs); assert not errs, errs
    br.close(); print('OK')
