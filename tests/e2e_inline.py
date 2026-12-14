"""Lecture normale (hors vue feuille) : la feuille est rangée DERRIÈRE sa page, un peu vers la droite, en transparence ; un clic dessus l'ouvre."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
import pymupdf
d = pymupdf.open()
for i in range(3): d.new_page().insert_text((72, 100), f"Page {i+1}", fontsize=20)
d.save('/tmp/pdmdocs/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1366, 'height': 768}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); fresh(); pg.evaluate("localStorage.removeItem('pdm.prefs')"); open_doc(pg); pg.evaluate('setZoom(1.5)'); pg.wait_for_timeout(800)
    pg.evaluate("prefs.sheetMode = 'side'; savePrefs()")
    pg.evaluate("addSheet(2, 'blank', 'side')"); pg.wait_for_timeout(2500)
    pg.evaluate("exitSheetView()"); pg.wait_for_timeout(800)
    # on recharge le document : plus de vue feuille, mais le réglage « côte à côte » s'applique
    pg.reload(); pg.wait_for_timeout(500); open_doc(pg); pg.wait_for_timeout(1500)
    r = pg.evaluate("pages.map((p,i)=>{const b=p.div.getBoundingClientRect(); return [i+1, Math.round(b.left), Math.round(b.top)]})"); print(r, pg.evaluate("document.body.className"))
    assert not pg.evaluate("!!sheetView")
    print(pg.evaluate("[prefs.sheetMode, JSON.stringify(docMeta.sheets), document.body.className, innerWidth]"))
    chk = lambda: pg.evaluate("""(()=>{const a=pages[1].div.getBoundingClientRect(), b=pages[2].div.getBoundingClientRect(), cs=getComputedStyle(pages[2].div);
      return {dx:Math.round(b.left-a.left), dy:Math.round(b.top-a.top), op:+cs.opacity, peek:pages[2].div.classList.contains('sh-peek'), top:document.elementFromPoint(a.left+a.width/2,a.top+a.height/2)===pages[1].div||pages[1].div.contains(document.elementFromPoint(a.left+a.width/2,a.top+a.height/2))}})()""")
    pg.evaluate("window.scrollTo(0, pages[1].div.offsetTop-20)"); pg.wait_for_timeout(400); c = chk(); print(c)
    assert c['peek'] and 20 < c['dx'] < 120 and 0 <= c['dy'] < 40 and c['op'] < 0.8 and c['top'], c   # derrière, un peu à droite, transparente
    pg.evaluate("prefs.sheetMode = 'focus'; savePrefs(); applyPrefs()"); pg.wait_for_timeout(500)
    c = chk(); assert c['peek'] and 20 < c['dx'] < 120, c     # même avec « Feuille seule »
    # un clic sur la partie qui dépasse ouvre la feuille
    bb = pg.evaluate("(()=>{const b=pages[2].div.getBoundingClientRect(); return [b.right-8, b.top+200]})()")
    pg.evaluate("window.scrollTo(0, pages[1].div.offsetTop-20)"); pg.wait_for_timeout(400)
    bb = pg.evaluate("(()=>{const b=pages[2].div.getBoundingClientRect(); return [b.right-8, b.top+200]})()")
    pg.mouse.click(bb[0], bb[1]); pg.wait_for_timeout(1500)
    assert pg.evaluate("!!sheetView && sheetView.parent === 2"), 'le clic sur la feuille doit l\'ouvrir'
    print('erreurs', errs); assert not errs; print('OK')
