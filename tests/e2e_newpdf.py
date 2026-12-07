"""Nouveau PDF vierge : format, orientation, pages, fond ; le document s'ouvre et on peut y écrire."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf, glob
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.goto(B); pg.wait_for_selector('#newPdf'); pg.click('#newPdf'); pg.wait_for_selector('.dlg.nd')
    pg.fill('.dlg.nd input[type=text]', 'Test vierge e2e'); pg.select_option('.dlg.nd select', 'a5')
    pg.click('.dlg.nd .modes .seg-btn:has-text("Paysage")'); pg.fill('.dlg.nd input[type=number]', '3'); pg.click('.dlg.nd .modes .seg-btn:has-text("Carreaux")')
    pg.keyboard.press('Enter'); pg.wait_for_selector('.page', timeout=15000); pg.wait_for_timeout(800)
    f = f'{DOCS}/Test vierge e2e.pdf'; d = pymupdf.open(f)
    print(d.page_count, d[0].rect); assert d.page_count == 3 and abs(d[0].rect.width - 595) < 1 and abs(d[0].rect.height - 420) < 1
    assert sum(len(x['items']) for x in d[0].get_drawings()) > 20, 'carreaux'
    assert pg.evaluate("pages.length") == 3
    # Échap ferme sans créer ; valeurs invalides refusées
    pg.goto(B); pg.click('#newPdf'); pg.keyboard.press('Escape'); assert pg.locator('.dlg.nd').count() == 0
    import urllib.request, json
    for bad in ({'pages': 0}, {'pages': 999}, {'format': 'zz'}):
        r = urllib.request.Request(B + '/api/docs/new', data=json.dumps(bad).encode(), headers={'Content-Type': 'application/json', 'X-DW': '1'})
        try: urllib.request.urlopen(r); assert False, bad
        except urllib.error.HTTPError as e: assert e.code == 400, (bad, e.code)
    for x in glob.glob(f'{DOCS}/Test vierge e2e*'): os.remove(x)
    for x in glob.glob(f'{DOCS}/.brouillons/Test vierge e2e*'): os.remove(x)
    print('erreurs', errs); assert not errs; print('OK')
