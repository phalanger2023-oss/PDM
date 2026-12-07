"""Clic droit sur une miniature : dupliquer, tourner, supprimer des pages ; le brouillon suit la renumérotation."""
import sys, io, json, urllib.request
sys.path.insert(0, __import__('os').path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open()
for i in range(3):
    pg = d.new_page(); pg.insert_text((72, 100), f"Page {i+1}", fontsize=24)
data = d.tobytes(); d.close()
bd = '----x'; body = (f'--{bd}\r\nContent-Disposition: form-data; name="file"; filename="PageOps.pdf"\r\nContent-Type: application/pdf\r\n\r\n').encode() + data + f'\r\n--{bd}--\r\n'.encode()
req = urllib.request.Request(B + '/api/docs', data=body, headers={'Content-Type': f'multipart/form-data; boundary={bd}'}); name = json.load(urllib.request.urlopen(req))['name']; print('doc', name)
def pages_count(): return len(pymupdf.open(stream=urllib.request.urlopen(B + f'/api/docs/{name}/pdf').read(), filetype='pdf'))
try:
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1400, 'height': 900}); pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda dlg: dlg.accept())
        open_doc(pg, name)
        pg.click('#thumbsBtn') if pg.evaluate("$('thumbs').hidden") else None; pg.wait_for_timeout(500)
        pg.evaluate("document.querySelector('input[value=text]').click()")
        r = pg.locator('.page').nth(1); r.scroll_into_view_if_needed(); bb = r.bounding_box()
        pg.mouse.click(bb['x'] + 150, bb['y'] + 250); pg.wait_for_timeout(250); pg.keyboard.type("Sur page 2"); pg.keyboard.press('Escape'); pg.wait_for_timeout(1500)
        assert pg.evaluate("textboxes[0].page") == 2
        # dupliquer la page 1
        pg.locator('.thumb').nth(0).click(button='right'); pg.click('.pgitem:has-text("Dupliquer")'); pg.wait_for_selector('.page >> nth=3', timeout=15000); pg.wait_for_timeout(800)
        print('pages', pages_count(), 'zone page', pg.evaluate("textboxes[0].page")); assert pages_count() == 4 and pg.evaluate("textboxes[0].page") == 3
        # tourner la page 2 (Ctrl+clic puis clic droit)
        pg.locator('.thumb').nth(1).click(button='right'); pg.click('.pgitem:has-text("Tourner à droite")'); pg.wait_for_timeout(1500)
        rot = pymupdf.open(stream=urllib.request.urlopen(B + f'/api/docs/{name}/pdf').read(), filetype='pdf')[1].rotation; print('rotation page 2', rot); assert rot == 90
        # supprimer la page 1 : la zone (page 3) passe en page 2
        pg.locator('.thumb').nth(0).click(button='right'); pg.click('.pgitem:has-text("Supprimer")'); pg.wait_for_timeout(1800)
        print('pages', pages_count(), 'zone page', pg.evaluate("textboxes[0].page")); assert pages_count() == 3 and pg.evaluate("textboxes[0].page") == 2
        # réordonner : la page 2 passe en dernier → la zone (page 2) suit en page 3 ; page blanche avant la page 1 → page 4
        pg.wait_for_selector('.thumb >> nth=2'); pg.wait_for_timeout(500)
        pg.locator('.thumb').nth(1).click(button='right'); pg.click('.pgitem:has-text("Descendre")'); pg.wait_for_timeout(2200)
        print('zone après descente', pg.evaluate("textboxes[0].page")); assert pg.evaluate("textboxes[0].page") == 3
        pg.wait_for_selector('.thumb >> nth=2'); pg.wait_for_timeout(500)
        pg.locator('.thumb').nth(0).click(button='right'); pg.click('.pgitem:has-text("Page blanche avant")'); pg.wait_for_timeout(2200)
        print('zone après page blanche', pg.evaluate("textboxes[0].page"), 'pages', pages_count()); assert pages_count() == 4 and pg.evaluate("textboxes[0].page") == 4
        print('erreurs', errs); assert not errs; print('OK'); b.close()
finally:
    try: urllib.request.urlopen(urllib.request.Request(B + f'/api/docs/{name}', method='DELETE'))
    except Exception as e: print('nettoyage', e)
