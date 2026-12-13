"""Notes de version : pastille « nouveau », filtres, compteurs, marquage comme vu."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
fresh()
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_context().new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(B); pg.wait_for_timeout(1200)
    assert pg.evaluate("localStorage.getItem('pdm.seenVersion')"), 'première visite : marquée comme vue'
    assert pg.locator('#relBtn.unseen').count() == 0
    # simule une visite plus ancienne → pastille
    pg.evaluate("localStorage.setItem('pdm.seenVersion','1.9.0')"); pg.reload(); pg.wait_for_timeout(1200)
    assert pg.locator('#relBtn.unseen .rel-dot').count() == 1; print(pg.inner_text('#relBtn'))
    pg.click('#relBtn'); pg.wait_for_selector('#relDlg[open] details.rel')
    tags = pg.locator('#relDlg .rel-tag').all_inner_texts(); print(tags); assert 'Dernière version' in tags and 'Nouveau' in tags
    n_all = pg.locator('#relDlg details.rel').count(); assert pg.locator('#relDlg .rel-counts').first.inner_text()
    pg.click('#relDlg .rel-chip:has-text("Corrections")'); pg.wait_for_timeout(200)
    n_fix = pg.locator('#relDlg details.rel').count(); print(n_all, n_fix); assert n_fix <= n_all
    pg.click('#relDlg .rel-chip:has-text("Tout")'); assert pg.locator('#relDlg details.rel').count() == n_all
    assert pg.locator('#relBtn.unseen').count() == 0 and pg.evaluate("localStorage.getItem('pdm.seenVersion')") == pg.evaluate("fetch('/api/releases').then(r=>r.json()).then(d=>d.version)")
    pg.click('#relDlg .rel-chip:has-text("Tout déplier")'); pg.wait_for_timeout(100)
    # recherche d'un mot (sans accent, majuscules ignorées), surlignage, effacement
    pg.fill('#relDlg .rel-search', 'FORMULES'); pg.wait_for_timeout(250)
    assert pg.locator('#relDlg .rel-list mark').count() >= 1 and 'trouvée' in pg.inner_text('#relDlg .rel-found')
    for t in pg.locator('#relDlg .rel-list li').all_inner_texts(): assert 'formules' in t.lower(), t
    pg.fill('#relDlg .rel-search', 'zzzzqq'); pg.wait_for_timeout(200); assert 'Aucune entrée' in pg.inner_text('#relDlg .rel-list')
    pg.fill('#relDlg .rel-search', 'clavier belge'); pg.wait_for_timeout(200); assert pg.locator('#relDlg .rel-list mark').count() >= 2
    pg.press('#relDlg .rel-search', 'Escape'); pg.wait_for_timeout(200); assert pg.locator('#relDlg details.rel').count() == n_all and pg.locator('#relDlg[open]').count() == 1
    print('erreurs', errs); assert not errs; print('OK'); br.close()
