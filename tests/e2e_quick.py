import sys, os, json, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright
from tests.pdmh import B, open_doc
from tests.quickfix import make
D = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
make(os.path.join(D, 'Journal.pdf'))
try: urllib.request.urlopen(urllib.request.Request(B + '/api/docs/Journal.pdf/project', method='DELETE'))
except Exception: pass
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 900})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.clock.set_fixed_time('2026-12-15T12:00:00')  # mardi
    open_doc(pg, 'Journal.pdf')
    pg.keyboard.press('Alt+j'); pg.wait_for_selector('#quickInput', state='visible')
    pg.fill('#quickInput', '14/12/2026 MATH test chapitre 3 ; HST la révolution ; 15/12/2026 EN idioms ex 4')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(800)
    tbs = pg.evaluate("textboxes.map(t=>({p:t.page,x0:t.x0,y0:t.y0,y1:t.y1,t:t.paras.map(p=>p.map(r=>r.t).join('')).join('|'),s:t.size}))")
    print(tbs)
    assert len(tbs) == 3, tbs
    m = [t for t in tbs if 'MATH' not in t['t'] and 'test chapitre' in t['t']][0]
    assert m['p'] == 1 and m['x0'] >= 322 and m['s'] == 12
    assert any('idioms' in t['t'] and t['y0'] > 300 for t in tbs)
    assert 'révolution' in ' '.join(t['t'] for t in tbs)
    assert pg.input_value('#quickInput') == ''
    # même ligne : le texte s'ajoute à la zone existante
    # même cours le même jour : 2e heure (nouvelle zone, plus bas) ; un 3e ajout se met à la suite
    pg.fill('#quickInput', '14/12/2026 MATH exercices p.12'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    tb = pg.evaluate("textboxes.map(t=>({y:t.y0,t:t.paras.map(p=>p.map(r=>r.t).join('')).join('|')}))")
    assert len(tb) == 4, tb
    m1 = [t for t in tb if 'test chapitre' in t['t']][0]; m2 = [t for t in tb if 'exercices p.12' in t['t']][0]
    assert m2['y'] > m1['y'] + 20 and 'exercices p.12' not in m1['t'], tb
    assert 'MATH' in pg.inner_text('.qk-feed') and '2e heure' in pg.inner_text('.qk-feed')
    pg.fill('#quickInput', '14/12/2026 MATH encore'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    assert pg.evaluate("textboxes.length") == 4 and 'encore' in pg.evaluate("textboxes.map(t=>t.paras.map(p=>p.map(r=>r.t).join('')).join('|')).join('#')")
    # Entrée sur champ vide : recopie le dernier texte sur la 2e heure (cours de 2 h), rien pour un cours d'une heure
    pg.fill('#quickInput', '15/12/2026 GEO les ressources'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    n0 = pg.evaluate("textboxes.length"); assert 'Entrée' in pg.inner_text('.qk-feed')
    pg.fill('#quickInput', ''); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    assert pg.evaluate("textboxes.length") == n0 + 1 and '2e heure' in pg.inner_text('.qk-feed')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(400); assert pg.evaluate("textboxes.length") == n0 + 1  # plus rien à recopier
    pg.fill('#quickInput', '15/12/2026 EN idioms'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    n1 = pg.evaluate("textboxes.length"); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    assert pg.evaluate("textboxes.length") == n1 and 'une heure' in pg.inner_text('.qk-feed')
    # code inconnu : message d'erreur avec les codes du jour, rien d'ajouté
    nn = pg.evaluate('textboxes.length')
    pg.fill('#quickInput', '14/12/2026 P90 truc'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    msg = pg.inner_text('.qk-feed'); assert 'P90' in msg and 'MATH' in msg, msg
    assert pg.evaluate("textboxes.length") == nn
    # annuler
    pg.click('.qk-undo'); pg.wait_for_timeout(500)
    # mots relatifs + /étude (barrer) : aujourd'hui = mardi 15/12
    ns = pg.evaluate("shapes.length"); nt = pg.evaluate("textboxes.length")
    pg.fill('#quickInput', 'hier RL leçon 5'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    assert pg.evaluate("textboxes.length") == nt + 1 and 'RL' in pg.inner_text('.qk-feed') and '14/12' in pg.inner_text('.qk-feed')
    pg.fill('#quickInput', '/étude demain FR'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    assert pg.evaluate("shapes.length") == ns + 1 and 'annulé' in pg.inner_text('.qk-feed'), pg.inner_text('.qk-feed')
    sh = pg.evaluate("shapes[shapes.length-1]"); assert sh['kind'] == 'line' and sh['y0'] == sh['y1'] and sh['page'] == 2 or sh['page'] >= 1, sh
    pg.fill('#quickInput', '/étude demain FR'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
    assert pg.evaluate("shapes.length") == ns and 'rétabli' in pg.inner_text('.qk-feed')
    pg.fill('#quickInput', '/étude demain FR'); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
    # /rempli : tableau d'une journée (lundi 14/12 = hier), une ligne par période
    pg.fill('#quickInput', '/rempli hier'); pg.keyboard.press('Enter'); pg.wait_for_selector('.qk-table input', timeout=5000)
    assert pg.locator('.qk-table input').count() == 7 and 'Lundi 14/12' in pg.inner_text('.qk-dh'), pg.locator('.qk-table input').count()
    assert pg.locator('.qk-table .qk-c').all_inner_texts()[:3] == ['MATH', 'MATH', 'EN']
    ins = pg.locator('.qk-table input'); ins.nth(0).fill('devoir p.4'); pg.click('.qk-table .qk-dn >> nth=0'); assert ins.nth(1).input_value() == 'devoir p.4'
    ins.nth(2).fill('quiz'); n0 = pg.evaluate("textboxes.length"); pg.keyboard.press('Control+Enter'); pg.wait_for_timeout(600)
    assert '3 lignes écrites' in pg.inner_text('.qk-feed') and not pg.is_visible('.qk-table') and pg.evaluate("textboxes.length") > n0
    assert 'devoir p.4' in pg.evaluate("textboxes.map(t=>t.paras.map(p=>p.map(r=>r.t).join('')).join('|')).join('#')")
    # /remplir tout : seuls les jours encore vides, les jours déjà remplis (même à moitié) sont ignorés
    pg.fill('#quickInput', '/remplir tout mer'); pg.keyboard.press('Enter'); pg.wait_for_timeout(800)
    assert not pg.is_visible('.qk-table') and 'déjà remplis' in pg.inner_text('.qk-feed'), pg.inner_text('.qk-feed')
    assert not errs, errs
    pg.screenshot(path='/tmp/quick.png')
    # le PDF final contient bien les textes, à côté du bon code
    pg.close(); pg = br.new_context(accept_downloads=True, viewport={'width': 1300, 'height': 900}).new_page(); open_doc(pg, 'Journal.pdf')
    with pg.expect_download() as dl: pg.click('#download')
    import pymupdf
    f = pymupdf.open(dl.value.path()); w = f[0].get_text('words')
    txt = [x for x in w if x[4] == 'idioms'][0]; t1 = [x for x in w if x[4] == 'chapitre'][0]
    assert 585 < txt[1] < 625 and txt[0] > 320, txt  # période 9 de mardi
    assert 50 < t1[1] < 85 and t1[0] > 320, t1       # période 1-2 de lundi
    # depuis l'accueil, sans ouvrir le document : la ligne est écrite directement dans le brouillon du journal
    # (le journal habituel est le dernier document utilisé avec la saisie rapide : Journal.pdf)
    pg = br.new_context(viewport={'width': 1300, 'height': 900}).new_page(); pg.goto(B + '/'); pg.wait_for_timeout(1200)
    assert pg.is_visible('#quickBtn') and pg.is_enabled('#quickBtn')
    pg.keyboard.press('Alt+j'); pg.wait_for_selector('#quickInput', state='visible')
    pg.fill('#quickInput', '15/12/2026 SCS gestes sociaux ; 16/12/2026 FR connecteurs')
    pg.keyboard.press('Enter'); pg.wait_for_selector('.qk-feed .qk-chip.ok', timeout=5000)
    assert 'SCS' in pg.inner_text('.qk-feed')
    pj = json.load(urllib.request.urlopen(B + '/api/docs/Journal.pdf/project'))['project']['state']['textboxes']
    texts = ' '.join(r['t'] for t in pj for pa in t['paras'] for r in pa)
    assert 'gestes sociaux' in texts and 'connecteurs' in texts, pj
    n = len(pj)
    pg.fill('#quickInput', '15/12/2026 P90 truc'); pg.keyboard.press('Enter'); pg.wait_for_timeout(600)
    assert 'P90' in pg.inner_text('.qk-feed')
    assert len(json.load(urllib.request.urlopen(B + '/api/docs/Journal.pdf/project'))['project']['state']['textboxes']) == n
    assert pg.inner_text('.qk-jname') == 'Journal'
    import shutil; shutil.copy(os.path.join(D, 'Journal.pdf'), os.path.join(D, 'JDC 2.pdf'))
    pg.click('.qk-x'); pg.keyboard.press('Alt+j'); pg.click('.qk-jbtn')
    opts = pg.locator('.qk-sel option').all_inner_texts(); assert 'JDC 2' in opts and 'Journal' in opts, opts
    pg.select_option('.qk-sel', 'JDC 2.pdf'); pg.wait_for_selector('.qk-jname:has-text("JDC 2")', timeout=5000)
    assert json.load(urllib.request.urlopen(B + '/api/journal'))['doc'] == 'JDC 2.pdf'
    os.remove(os.path.join(D, 'JDC 2.pdf'))
    assert json.load(urllib.request.urlopen(B + '/api/journal'))['doc'] in ('Journal.pdf', None)  # fichier disparu : retour au journal trouvé par son nom
    open_doc(pg, 'Journal.pdf'); pg.wait_for_timeout(500)
    assert pg.evaluate("textboxes.length") == n
    br.close()
print('OK quick')
