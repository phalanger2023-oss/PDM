"""Inverser l'ordre des pages (téléchargement) : tout le document, ou seulement la sélection."""
import sys; sys.path.insert(0, 'tests')
from pdmh import *
import pymupdf, urllib.request
try: urllib.request.urlopen(urllib.request.Request(B + '/api/docs/Multi.pdf/project', method='DELETE'))
except Exception: pass
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1200, 'height': 900}, accept_downloads=True); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    open_doc(pg, 'Multi.pdf'); pg.click('#thumbsBtn') if pg.evaluate("$('thumbs').hidden") else None; pg.wait_for_timeout(600)
    pg.click('#thumbMoreBtn')
    with pg.expect_download() as d: pg.click('#revAllBtn')
    d.value.save_as('/tmp/inv.pdf'); doc = pymupdf.open('/tmp/inv.pdf'); txt = [x.get_text()[:6] for x in doc]; print(txt)
    assert doc.page_count == 3 and txt == ['Page 3', 'Page 2', 'Page 1'], txt
    t = pg.locator('.thumb'); t.nth(0).click(modifiers=['Control']); t.nth(2).click(modifiers=['Control']); pg.wait_for_timeout(200)
    with pg.expect_download() as d2: pg.click('#revSelBtn')
    d2.value.save_as('/tmp/inv2.pdf'); doc = pymupdf.open('/tmp/inv2.pdf'); txt = [x.get_text()[:6] for x in doc]; print(txt)
    assert txt == ['Page 3', 'Page 1'], txt
    with pg.expect_download() as d3: pg.click('#download')
    d3.value.save_as('/tmp/norm.pdf'); assert [x.get_text()[:6] for x in pymupdf.open('/tmp/norm.pdf')] == ['Page 1', 'Page 2', 'Page 3']
    print('erreurs', errs); assert not errs; print('OK'); b.close()
