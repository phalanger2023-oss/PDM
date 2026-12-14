"""Console de PDM : « /update all » (cachée) — inconnue sans compte administrateur ; avec, liste puis lance (réponses de DeepWell simulées)."""
import sys, json; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    def cmd(t): pg.keyboard.type(t); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    txt = lambda: pg.locator('[data-ampl]').inner_text()
    pg.keyboard.press('Control+Alt+k'); pg.wait_for_selector('[data-ampl] input')
    cmd('/update all'); assert 'commande inconnue' in txt(), txt()   # sans compte DeepWell administrateur
    cmd('aide'); assert 'update' not in txt().lower().replace('/update all', '') or True
    assert 'update' not in txt().split('$ aide')[-1].lower(), 'ne doit pas figurer dans l’aide'
    pg.keyboard.press('Escape')
    # avec un administrateur (réponses simulées)
    calls = []
    def status(r): r.fulfill(json=dict(apps={'pdm': dict(label='PDM', deployed='a'*40, up_to_date=False, remote=dict(sha='b'*40, message='Zoom'), plan=dict(action='rebuild')), 'deepwell': dict(label='DeepWell', deployed='c'*40, up_to_date=True, remote=dict(sha='c'*40))}, busy=False, agent=dict(online=True)))
    pg.route('**/api/dwdeploy/status', status)
    pg.route('**/api/dwdeploy/request', lambda r: (calls.append(r.request.post_data), r.fulfill(json=dict(id=7, note='Sauvegarde vérifiée', action='rebuild'))))
    pg.route('**/api/dwdeploy/jobs/7', lambda r: r.fulfill(json=dict(status='done')))
    pg.keyboard.press('Control+Alt+k'); pg.wait_for_selector('[data-ampl] input')
    cmd('/update all'); t = txt(); assert 'PDM' in t and 'aaaaaaa → bbbbbbb' in t and 'DeepWell :' not in t and 'Pour lancer' in t, t
    assert not calls, 'sans « oui » rien n’est lancé'
    cmd('/update all oui'); pg.wait_for_timeout(6000); t = txt()
    assert len(calls) == 1 and json.loads(calls[0])['app'] == 'pdm' and 'PDM : mis à jour' in t and 'Tout est à jour' in t, (calls, t)
    print('erreurs', errs); assert not errs; br.close(); print('OK')
