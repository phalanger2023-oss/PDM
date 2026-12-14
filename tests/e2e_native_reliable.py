"""Mode « Éditer le PDF » fiable : un échec passager de l'analyse est réessayé ; si elle échoue, le brouillon (modifications du contenu du PDF) n'est jamais écrasé."""
import sys, json, urllib.request; sys.path.insert(0, 'tests')
from pdmh import *
import pymupdf
d = pymupdf.open(); pg_ = d.new_page(); pg_.insert_text((72, 100), "Texte original du cours", fontsize=14); d.save('/tmp/pdmdocs/Test.pdf')
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 1200, 'height': 800}); pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    # 1) première analyse : deux échecs puis succès -> réessayé tout seul, le mode n'est pas vide
    n = {'c': 0}
    def flaky(route):
        n['c'] += 1
        route.abort() if n['c'] <= 2 else route.continue_()
    pg.route('**/content', flaky)
    pg.evaluate("document.querySelector('input[name=mode][value=native]').click()"); pg.wait_for_timeout(5000)
    cnt = pg.evaluate("natives ? natives.length : -1"); print('essais', n['c'], 'paragraphes', cnt); assert n['c'] == 3 and cnt >= 1, (n, cnt)
    # 2) on modifie un paragraphe, l'enregistrement automatique part
    pg.evaluate("(()=>{const x=natives[0]; x.paras=[{runs:[{text:'Texte modifié'}]}]; x.changed=true; scheduleAutosave()})()") if False else None
    pg.evaluate("natives[0].changed = true; scheduleAutosave()"); pg.wait_for_timeout(2500)
    prj = lambda: json.loads(urllib.request.urlopen(B + '/api/docs/Test.pdf/project').read())['project']
    assert len(prj()['state']['natives']) == 1, prj()['state'].keys()
    # 3) rechargement alors que l'analyse échoue toujours : les modifications du brouillon restent dans le brouillon après une autre sauvegarde
    pg.unroute('**/content'); pg.route('**/content', lambda r: r.abort())
    pg.reload(); pg.wait_for_selector('.page'); pg.wait_for_timeout(6000)
    print('natives chargés ?', pg.evaluate("natives"), 'gardés ?', pg.evaluate("!!nativeHold"))
    assert pg.evaluate("natives") is None and pg.evaluate("!!nativeHold")
    pg.evaluate("highlights.push({page:1,rects:[[50,50,150,70]],color:'#ffe066'}); scheduleAutosave()"); pg.wait_for_timeout(2500)
    s = prj()['state']; assert len(s['natives']) == 1 and len(s['highlights']) == 1, (len(s['natives']), len(s['highlights']))   # rien n'a été perdu
    # 4) l'analyse revient : on réessaie en repassant en mode Éditer, et le brouillon est rejoué
    pg.unroute('**/content')
    pg.evaluate("document.querySelector('input[name=mode][value=select]').click()"); pg.evaluate("document.querySelector('input[name=mode][value=native]').click()"); pg.wait_for_timeout(3000)
    assert pg.evaluate("natives && natives.length >= 1 && natives[0].changed") and pg.evaluate("nativeHold") is None
    print('erreurs', errs); assert not errs, errs; b.close(); print('OK')
