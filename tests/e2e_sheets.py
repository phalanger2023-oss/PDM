"""Feuilles de développement : création (touche S), fonds, vue focus / côte à côte, plusieurs feuilles, miniatures, export, suivi des opérations de pages."""
import sys, json, urllib.request, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
def fresh_pdf():
    d = pymupdf.open()
    for i in range(1, 4):
        p = d.new_page(); p.insert_text((72, 100), f"Page {i} - Bonjour le monde", fontsize=20)
    d.save(f'{DOCS}/Test.pdf')
def sheets(pg): return pg.evaluate("docMeta.sheets.map(s => [s.n, s.parent, s.bg])")
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    fresh_pdf(); fresh(); open_doc(pg); pg.click('#thumbsBtn'); pg.wait_for_timeout(500)
    # S : crée la feuille de la page 1 et l'affiche seule, le cours estompé
    pg.keyboard.press('s'); pg.wait_for_function("document.body.classList.contains('sheet-focus')", timeout=15000); pg.wait_for_timeout(600)
    print('feuilles', sheets(pg)); assert sheets(pg) == [[2, 1, 'blank']] and pg.evaluate("pages.length") == 4
    vis = pg.evaluate("[...document.querySelectorAll('.page')].map(p => p.classList.contains('sh-hide'))"); print('masquées', vis); assert vis == [False, False, True, True]
    r = pg.evaluate("(()=>{const r=pages[1].div.getBoundingClientRect(), v=document.getElementById('viewer').getBoundingClientRect(); return [r.left, r.right, v.left, v.right]})()")
    assert abs((r[0] + r[1]) / 2 - (r[2] + r[3]) / 2) < 30, r  # la feuille est centrée
    assert pg.evaluate("document.querySelectorAll('.thumbw.sheet').length") == 1 and 'feuille 1.1' in pg.inner_text('.thumbw.sheet .thumb')
    # fond : carreaux (le document est rechargé, la vue feuille revient)
    pg.click('.sheetbgs [data-bg=grid]'); pg.wait_for_function("docMeta.sheets[0] && docMeta.sheets[0].bg === 'grid' && document.body.classList.contains('sheet-focus')", timeout=15000); pg.wait_for_timeout(500)
    d = pymupdf.open(f'{DOCS}/Test.pdf'); assert sum(len(x['items']) for x in d[1].get_drawings()) > 20 and d[0].get_text().startswith('Page 1')
    print('fond carreaux OK')
    # côte à côte
    pg.keyboard.press('Shift+S'); pg.wait_for_function("document.body.classList.contains('sheet-side')", timeout=15000); pg.wait_for_timeout(1500)
    r = pg.evaluate("[pages[0].div, pages[1].div].map(d => { const b = d.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.right)] })"); print('côte à côte', r)
    assert r[0][1] <= r[1][0] and r[1][1] <= 1300
    # une 2e feuille, empilée sous la première
    pg.click('#sbAdd'); pg.wait_for_function("docMeta.sheets.length === 2 && document.body.classList.contains('sheet-side')", timeout=15000); pg.wait_for_timeout(1500)
    t = pg.evaluate("[pages[1], pages[2]].map(p => Math.round(p.div.getBoundingClientRect().top))"); print('tops', t); assert t[1] > t[0] and sheets(pg) == [[2, 1, 'grid'], [3, 1, 'blank']]
    # page courante de la 3e miniature (page 2 du cours) : on revient aux pages de base
    pg.locator('.thumb').nth(3).click(); pg.wait_for_function("!document.body.classList.contains('sheet-mode')", timeout=15000); pg.wait_for_timeout(800)
    assert pg.evaluate("document.querySelectorAll('.page.sh-hide').length") == 0
    # clic sur la miniature d'une feuille : la vue feuille s'ouvre
    pg.locator('.thumbw.sheet .thumb').nth(1).click(); pg.wait_for_function("document.body.classList.contains('sheet-mode')", timeout=15000)
    pg.keyboard.press('s'); pg.wait_for_function("!document.body.classList.contains('sheet-mode')", timeout=15000)
    # export : les feuilles suivent leur page, l'une après l'autre
    with pg.expect_download() as dl: pg.click('#download')
    dl.value.save_as('/tmp/sheets-out.pdf'); out = pymupdf.open('/tmp/sheets-out.pdf'); print('export', [x.get_text().strip()[:6] for x in out]); assert out.page_count == 5 and out[0].get_text().startswith('Page 1') and out[1].get_text().strip() == '' and out[3].get_text().startswith('Page 2')
    # une zone de texte écrite sur la feuille reste sur la feuille quand on réordonne
    pg.evaluate("pageOp('reorder', [], 0, { order: [4, 5, 1, 2, 3] })"); pg.wait_for_timeout(3000)
    print('après réordonner', sheets(pg)); assert sheets(pg) == [[4, 3, 'grid'], [5, 3, 'blank']]
    # supprimer la page du cours : ses feuilles redeviennent des pages ordinaires
    pg.evaluate("pageOp('delete', [3])"); pg.wait_for_timeout(3000)
    print('après suppression', sheets(pg)); assert sheets(pg) == []
    print('erreurs', errs); assert not errs
    fresh_pdf(); print('OK')
