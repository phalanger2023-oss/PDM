"""Zoom sans rechargement : les pages et leur image ne sont ni recréées ni vidées pendant/après le zoom ; l'image nette remplace l'ancienne d'un coup."""
import sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from pdmh import *
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1000, 'height': 800}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    open_doc(pg)
    pg.evaluate("window.__d=document.querySelector('.page'); window.__blank=0; window.__mo=new MutationObserver(()=>{const c=window.__d.querySelector('canvas'); if(!c||c.width<=1) window.__blank++;}); window.__mo.observe(document.getElementById('viewer'),{childList:true,subtree:true,attributes:true})")
    s0 = pg.evaluate("SCALE"); w0 = pg.evaluate("window.__d.getBoundingClientRect().width")
    pg.click('#zoomIn'); pg.wait_for_timeout(1500)
    assert pg.evaluate("SCALE") > s0
    assert pg.evaluate("window.__d===document.querySelector('.page')"), 'la page a été recréée (rechargement)'
    assert pg.evaluate("window.__d.getBoundingClientRect().width") > w0 * 1.03
    assert pg.evaluate("window.__blank") == 0, 'page blanche pendant le zoom'
    k = pg.evaluate("(()=>{const p=pages[0];return p.canvas.width/p.vp.width})()"); print('finesse', k); assert k >= 0.99, k
    pg.keyboard.press('Control+0') if False else None
    pg.click('#zoomOut'); pg.wait_for_timeout(1500)
    assert pg.evaluate("window.__d===document.querySelector('.page')")
    print('erreurs', errs); assert not errs; b.close(); print('OK')
