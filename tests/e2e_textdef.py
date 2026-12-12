"""Texte par défaut (Réglages) : s'applique aux documents sans réglages propres, ne remplace JAMAIS ceux d'un document déjà réglé."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open(); d.new_page().insert_text((72, 100), "Page 1", fontsize=20); d.save('/tmp/pdmdocs/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); fresh(); pg.evaluate("localStorage.removeItem('prefs')"); open_doc(pg); pg.wait_for_timeout(500)
    assert pg.evaluate("defaults.size") == 14
    # le document est réglé à la main : taille 30 (enregistré dans le document)
    pg.evaluate("applyStyle({size: 30})"); pg.wait_for_timeout(600)
    # défaut global via les Réglages : 22, serif
    pg.click('#moreBtn'); pg.click('#settingsBtn'); pg.click('.settab[data-tab="edition"]')
    pg.select_option('#tdFont', 'tiro'); pg.fill('#tdSize', '22'); pg.press('#tdSize', 'Tab'); pg.wait_for_timeout(300)
    assert pg.evaluate("prefs.textDef.size") == 22 and pg.evaluate("prefs.textDef.font") == 'tiro', pg.evaluate("JSON.stringify(prefs.textDef)")
    assert pg.evaluate("defaults.size") == 30, "le document déjà réglé garde sa taille"
    # rechargement : même document -> toujours 30 ; autre document neuf -> 22
    pg.reload(); pg.wait_for_timeout(500); open_doc(pg); pg.wait_for_timeout(800)
    assert pg.evaluate("defaults.size") == 30 and pg.evaluate("defaults.font") == 'helv', pg.evaluate("JSON.stringify(defaults)")
    fresh(); pg.reload(); pg.wait_for_timeout(500); open_doc(pg); pg.wait_for_timeout(800)
    assert pg.evaluate("defaults.size") == 22 and pg.evaluate("defaults.font") == 'tiro', pg.evaluate("JSON.stringify(defaults)")
    pg.click('#moreBtn'); pg.click('#settingsBtn'); pg.click('.settab[data-tab="edition"]'); pg.click('#tdReset'); pg.wait_for_timeout(300)
    assert pg.evaluate("prefs.textDef") is None
    print('erreurs', errs); assert not errs; print('OK')
