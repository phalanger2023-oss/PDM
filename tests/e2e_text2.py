"""Éditeur de texte enrichi : saisie rapide, raccourcis, interligne, casse, rechercher/remplacer, formule, saut de page, compteur."""
import sys, os, json, urllib.request, io, glob
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
DOCS = os.environ.get('DOCS_DIR', '/tmp/pdmdocs')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 850}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' and 'favicon' not in m.text else None)
    pg.goto(B); pg.wait_for_selector('#newText'); pg.click('#newText'); pg.wait_for_selector('#txPaper', state='visible'); pg.wait_for_timeout(600)
    name = pg.evaluate("txDoc"); print('doc', name)
    pg.click('#txPaper')
    # saisie rapide : titre, puces, liste numérotée, citation
    pg.keyboard.type('# Mon titre'); pg.keyboard.press('Enter')
    pg.keyboard.type('- premier'); pg.keyboard.press('Enter'); pg.keyboard.type('deuxième'); pg.keyboard.press('Enter'); pg.keyboard.press('Enter')
    pg.keyboard.type('1. un'); pg.keyboard.press('Enter'); pg.keyboard.type('deux'); pg.keyboard.press('Enter'); pg.keyboard.press('Enter')
    pg.keyboard.type('Bonjour le monde. bonjour encore'); pg.keyboard.press('Enter')
    html = pg.evaluate("txPaper.innerHTML"); print(html)
    assert '<h1' in html and html.count('<ul') == 1 and html.count('<ol') == 1
    # raccourcis : titre 2 avec Ctrl+Alt+2
    pg.keyboard.type('Sous-titre'); pg.keyboard.press('Control+Alt+2'); assert '<h2' in pg.evaluate("txPaper.innerHTML")
    pg.keyboard.press('Enter'); pg.keyboard.type('Fin'); pg.keyboard.press('Enter')
    # casse : sélection d'un mot
    pg.evaluate("(()=>{const p=[...txPaper.querySelectorAll('p,div')].find(x=>x.textContent.startsWith('Bonjour')); const r=document.createRange(); r.selectNodeContents(p); const s=getSelection(); s.removeAllRanges(); s.addRange(r)})()")
    pg.select_option('select[aria-label="Changer la casse"]', 'up'); assert 'BONJOUR LE MONDE. BONJOUR ENCORE' in pg.evaluate("txPaper.innerHTML")
    pg.evaluate("(()=>{const p=[...txPaper.querySelectorAll('p,div')].find(x=>x.textContent.startsWith('BONJOUR')); const r=document.createRange(); r.selectNodeContents(p); const s=getSelection(); s.removeAllRanges(); s.addRange(r)})()")
    pg.select_option('select[aria-label="Interligne"]', '2'); assert 'line-height: 2' in pg.evaluate("txPaper.innerHTML").replace('line-height:2', 'line-height: 2')
    # rechercher / remplacer (deux fenêtres successives)
    pg.keyboard.press('Control+h'); pg.wait_for_selector('.dlg'); pg.keyboard.type('ENCORE'); pg.keyboard.press('Enter'); pg.wait_for_selector('.dlg-input'); pg.wait_for_timeout(200)
    pg.keyboard.type('toujours'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    assert 'toujours' in pg.evaluate("txPaper.innerHTML")
    # saut de page
    pg.evaluate("txPaper.focus(); const r=document.createRange(); r.selectNodeContents(txPaper); r.collapse(false); const s=getSelection(); s.removeAllRanges(); s.addRange(r)")
    pg.click('button[title^="Saut de page"]'); pg.keyboard.type('Page deux')
    # formule
    pg.keyboard.press('Control+m'); pg.wait_for_selector('#mathEd:not([hidden])', timeout=20000); pg.wait_for_timeout(800)
    pg.keyboard.press('Control+e'); pg.fill('#mathEd .me-code', '\\frac{a}{b} = \\ce{H2O}'); pg.wait_for_timeout(700); pg.keyboard.press('Escape')
    pg.wait_for_function("document.getElementById('mathEd').hidden"); pg.wait_for_timeout(1200)
    assert pg.evaluate("txPaper.querySelectorAll('img[alt*=\"frac\"]').length") == 1
    # compteur
    print(pg.inner_text('#txCount')); assert 'mot' in pg.inner_text('#txCount')
    pg.wait_for_timeout(2500)
    # export PDF : 2 pages, formule présente (image)
    r = urllib.request.urlopen(B + f'/api/texts/{urllib.parse.quote(name)}/export?fmt=pdf'); pdf = pymupdf.open('pdf', r.read())
    print('pages', pdf.page_count, [len(x.get_images()) for x in pdf]); assert pdf.page_count == 2 and len(pdf[1].get_images()) == 1 and 'Mon titre' in pdf[0].get_text()
    r = urllib.request.urlopen(B + f'/api/texts/{urllib.parse.quote(name)}/export?fmt=docx'); assert len(r.read()) > 3000
    for x in glob.glob(f'{DOCS}/{name}*') + glob.glob(f'{DOCS}/.brouillons/{name}*'): os.remove(x)
    print('erreurs', errs); assert not errs; print('OK')
