"""Panneau des pages 1.9 : cases à cocher, Ctrl+clic, barre d'actions, rotation, réordonner (glisser-déposer et menu), pages blanches, impression."""
import sys, json, urllib.request
sys.path.insert(0, __import__('os').path.dirname(__file__))
from pdmh import *
import pymupdf, os
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
def fresh_pdf():
    d = pymupdf.open()
    for i in range(1, 4):
        p = d.new_page(); p.insert_text((72, 100), f"Page {i} - Bonjour le monde", fontsize=20)
    d.save(f'{DOCS}/Test.pdf')
def texts():
    d = pymupdf.open(f'{DOCS}/Test.pdf'); return [p.get_text().strip()[:6] + ('' if not p.get_text().strip() else p.get_text().strip()[5:6]) for p in d]
def rots():
    d = pymupdf.open(f'{DOCS}/Test.pdf'); return [p.rotation for p in d]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    fresh_pdf(); fresh(); open_doc(pg); pg.click('#thumbsBtn'); pg.wait_for_timeout(600)
    # --- case à cocher : apparaît au survol, coche la page sans la changer
    pg.hover('.thumbw >> nth=1'); pg.check('.thumbchk >> nth=1'); pg.wait_for_timeout(200)
    assert pg.evaluate("[...selPages]") == [2]; assert not pg.evaluate("document.getElementById('thumbSel').hidden")
    assert 'page choisie' in pg.inner_text('#thumbCount')
    pg.check('.thumbchk >> nth=0'); assert pg.evaluate("[...selPages].sort()") == [1, 2]
    pg.uncheck('.thumbchk >> nth=0'); pg.uncheck('.thumbchk >> nth=1'); assert pg.evaluate("document.getElementById('thumbSel').hidden")
    # --- Ctrl+clic (existant) et « tout sélectionner »
    pg.locator('.thumb').nth(0).click(modifiers=['Control']); pg.locator('.thumb').nth(2).click(modifiers=['Control']); assert pg.evaluate("[...selPages].sort()") == [1, 3]
    pg.click('#selAllBtn'); assert pg.evaluate("selPages.size") == 3
    pg.click('#selAllBtn'); assert pg.evaluate("selPages.size") == 0
    print('sélection OK')
    # --- rotation de la sélection depuis la barre
    pg.check('.thumbchk >> nth=1'); pg.click('.thumbacts .tbtn >> nth=1'); pg.wait_for_timeout(2200)  # tourner à droite
    print('rotations', rots()); assert rots() == [0, 90, 0]
    # --- réordonner par glisser-déposer : page 3 avant la page 1
    pg.wait_for_selector('.thumbw >> nth=2'); pg.wait_for_timeout(500)
    src = pg.locator('.thumbw >> nth=2'); dst = pg.locator('.thumbw >> nth=0')
    bb = dst.bounding_box()
    src.drag_to(dst, target_position={'x': bb['width'] / 2, 'y': 8}); pg.wait_for_timeout(2500)
    print('ordre', texts(), rots()); assert texts()[0].startswith('Page 3') and texts()[1].startswith('Page 1')
    # --- menu clic droit : descendre
    pg.wait_for_selector('.thumb >> nth=2'); pg.wait_for_timeout(400)
    pg.locator('.thumb').nth(0).click(button='right'); assert pg.locator('.pgitem:has-text("Monter")').count() == 0
    pg.click('.pgitem:has-text("Descendre")'); pg.wait_for_timeout(2500)
    print('ordre', texts()); assert texts()[1].startswith('Page 3') and texts()[0].startswith('Page 1')
    # --- page blanche : entre les pages (+ au survol), via le menu, via le bouton
    n0 = len(texts()); pg.wait_for_selector('.thumbgap >> nth=1'); pg.wait_for_timeout(400)
    pg.hover('.thumbgap >> nth=1'); pg.click('.thumbgap >> nth=1'); pg.wait_for_timeout(2500)
    t = texts(); print('après +', t); assert len(t) == n0 + 1 and t[1] == '' and t[0].startswith('Page 1')
    pg.wait_for_selector('.thumb >> nth=3'); pg.wait_for_timeout(400)
    pg.locator('.thumb').nth(0).click(button='right'); pg.click('.pgitem:has-text("Page blanche avant")'); pg.wait_for_timeout(2500)
    t = texts(); print('avant', t); assert len(t) == n0 + 2 and t[0] == ''
    pg.wait_for_selector('.thumb >> nth=4'); pg.wait_for_timeout(400)
    pg.click('#addBlankBtn'); pg.wait_for_timeout(2500)
    assert len(texts()) == n0 + 3; print('pages', len(texts()))
    # taille d'une page blanche = celle des voisines
    d = pymupdf.open(f'{DOCS}/Test.pdf'); assert all((round(x.rect.width), round(x.rect.height)) in ((595, 842), (842, 595)) for x in d if not x.get_text().strip())
    # --- menu « Plus » : première page, inverser, imprimer
    pg.click('#thumbMoreBtn'); assert pg.locator('#firstPageBtn').count() == 1 and pg.locator('#revAllBtn').count() == 1 and pg.locator('.pgitem:has-text("Imprimer")').count() == 1
    pg.keyboard.press('Escape')
    # --- impression : le PDF est préparé et injecté dans un cadre caché (la boîte d'impression elle-même ne se teste pas)
    pg.evaluate("window.__printed = 0; HTMLIFrameElement.prototype.__x = 1")
    pg.evaluate("printPages([1, 2])"); pg.wait_for_selector('iframe.printframe', state='attached', timeout=8000)
    print('cadre impression OK')
    print('erreurs', errs); assert not errs
    fresh_pdf(); print('OK')
