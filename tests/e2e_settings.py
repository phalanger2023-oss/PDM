"""Réglages en onglets : navigation, libellés des outils, zoom à l'ouverture, valeurs par défaut des feuilles et formules."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
def fresh_pdf():
    d = pymupdf.open()
    for i in range(1, 4):
        p = d.new_page(); p.insert_text((72, 100), f"Page {i}", fontsize=20)
    d.save(f'{DOCS}/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    fresh_pdf(); fresh(); pg.goto(B); pg.evaluate("localStorage.clear()"); open_doc(pg)
    pg.click('#moreBtn'); pg.click('#settingsBtn'); pg.wait_for_selector('#settings:not([hidden])')
    # onglets
    for tab in ('interface', 'edition', 'feuilles', 'apparence'):
        pg.click(f'.settab[data-tab={tab}]'); assert pg.is_visible(f'.setpane[data-pane={tab}]') and pg.locator('.setpane:visible').count() == 1, tab
    # zoom à l'ouverture : largeur de la fenêtre
    pg.evaluate("setZoom(1)"); pg.click('#moreBtn'); pg.click('#settingsBtn'); pg.click('.settab[data-tab=edition]'); pg.click('#zoomOpenSeg [data-zoomopen=fit]')
    pg.keyboard.press('Escape'); pg.mouse.click(1250, 700)
    pg.reload(); pg.wait_for_selector('.page', timeout=15000); pg.wait_for_timeout(2500)
    z = pg.evaluate("SCALE"); print('zoom après ouverture', z); assert z > 1.05
    pg.click('#moreBtn'); pg.click('#settingsBtn')
    # libellés
    pg.click('.settab[data-tab=interface]'); pg.click('#labelsSeg [data-labels="1"]'); pg.wait_for_timeout(300)
    assert pg.evaluate("document.body.classList.contains('show-labels')") and pg.evaluate("prefs.labels") == 1
    assert 'Texte' in pg.evaluate("getComputedStyle(document.querySelector('.modes input[value=text] + span'), '::after').content")
    pg.click('#labelsSeg [data-labels="0"]'); assert not pg.evaluate("document.body.classList.contains('show-labels')")
    # feuilles et formules : valeurs par défaut
    pg.click('.settab[data-tab=feuilles]'); pg.click('#sheetBgSeg [data-sheetbg=grid]'); pg.click('#sheetModeSeg [data-sheetmode=side]'); pg.click('#mathModeSeg [data-mathmode=code]'); pg.fill('#mathSize', '24'); pg.keyboard.press('Tab')
    assert pg.evaluate("[prefs.sheetBg, prefs.sheetMode, prefs.mathMode, prefs.mathSize]") == ['grid', 'side', 'code', 24]
    pg.keyboard.press('Escape'); pg.mouse.click(1100, 500); pg.wait_for_timeout(300)
    # nouvelle formule : taille 24, saisie en code
    pg.mouse.move(400, 300); pg.keyboard.press('m'); pg.wait_for_selector('#mathEd:not([hidden])'); pg.wait_for_timeout(1000)
    assert pg.evaluate("textboxes[0].size") == 24 and pg.evaluate("document.getElementById('mathEd').dataset.mode") == 'code'
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    # nouvelle feuille : carreaux, côte à côte
    pg.mouse.click(700, 600); pg.keyboard.press('s'); pg.wait_for_function("document.body.classList.contains('sheet-mode')", timeout=15000); pg.wait_for_timeout(800)
    assert pg.evaluate("docMeta.sheets[0].bg") == 'grid' and pg.evaluate("document.body.classList.contains('sheet-side')")
    # réinitialiser
    pg.click('#moreBtn'); pg.click('#settingsBtn'); pg.click('#resetPrefs'); pg.wait_for_timeout(300)
    assert pg.evaluate("[prefs.sheetBg, prefs.mathSize, prefs.zoomOpen]") == ['blank', 18, 'last']
    print('erreurs', errs); assert not errs
    fresh_pdf(); print('OK')
