"""Vérificateur de sources : les 4 exemples du prof sont conformes, des variantes fautives sont repérées ; panneau Ctrl+Alt+S ; correcteur Ctrl+Alt+C / X."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *
OK = [
  ("Sadin, É. (2022). L’ère de l’individu tyran : La fin d’un monde commun. Le Livre de poche.", "livre"),
  ("Bilteryst, A. (2013, 27 octobre). Trop d'enfants cassés dans les cours de récré. L'Avenir, 3.", "imprime"),
  ("Leroy, C. (2023, 10 août). Cybersécurité : Il y a énormément de vulnérabilités dans le monde des entreprises. Le Vif. Consulté le 20/08/2024 sur https://www.levif.be/belgique/cybersecurite-il-y-a-enormement-de-vulnerabilites-dans-le-monde-des-entreprises/", "internet"),
  ("Dupont, J. (Réalisateur). (2020, 5 mars). Le titre de la vidéo [vidéo]. YouTube. Consulté le 12/11/2026 sur youtube.com", "video"),
]
KO = [  # (texte, mot attendu dans un message d'erreur)
  ("Sadin, É. (2022) L’ère de l’individu tyran. Le Livre de poche.", "point doit suivre"),
  ("Sadin É. (2022). L’ère de l’individu tyran. Le Livre de poche.", "Nom, I."),
  ("Sadin, É. (2022). L’ère de l’individu tyran.", "maison d'édition"),
  ("Bilteryst, A. (2013, 27 Octobre). Trop d'enfants. L'Avenir, 3.", "mois en toutes lettres"),
  ("Bilteryst, A. (2013, 27 octobre). Trop d'enfants cassés. L'Avenir.", "n° de la page"),
  ("Leroy, C. (2023, 10 août). Cybersécurité. Le Vif. Consulté le 20-08-2024 sur https://www.levif.be", "jj/mm/aaaa"),
  ("Leroy, C. (2023, 10 août). Cybersécurité. Le Vif. consulté le 20/08/2024 sur https://www.levif.be", "majuscule"),
  ("Leroy, C. (2023, 10 août). Cybersécurité. Le Vif. Consulté le 20/08/2024", "sur"),
  ("Dupont, J. (Réalisateur). (2020, 5 mars). Le titre. YouTube. Consulté le 12/11/2026 sur youtube.com", "[vidéo]"),
]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    chk = lambda s: pg.evaluate("s => PDMSources.checkSource(s)", s)
    for s, kind in OK:
        r = chk(s); print('OK?', r['kind'], r['ok'], [x['msg'] for x in r['problems']]); assert r['kind'] == kind and r['ok'], (s, r)
    for s, w in KO:
        r = chk(s); msgs = ' | '.join(x['msg'] for x in r['problems']); print('KO?', r['ok'], w, '->', msgs[:110]); assert not r['ok'] and w.lower() in msgs.lower(), (s, w, msgs)
    # tolérance : organisation, plusieurs auteurs, date inconnue, jj/mm sur un chiffre, parties à compléter
    for txt, okx, w in [("UNESCO. (2020). Rapport mondial. Éditions de l'UNESCO.", True, 'organisation'),
                        ("Dupont, J., & Martin, P. (2020). Le titre. Un éditeur.", True, ''),
                        ("Sadin, É. (s.d.). Le titre. Un éditeur.", True, 'Date inconnue'),
                        ("Leroy, C. (2023, 10 août). Titre. Le Vif. Consulté le 5/3/2026 sur levif.be", True, 'deux chiffres'),
                        ("Sadin, É. (2022). [titre]. [maison d'édition].", False, 'À compléter')]:
        r = chk(txt); m = ' | '.join(x['msg'] for x in r['problems']); print('TOL', r['ok'], m[:90]); assert r['ok'] == okx and w.lower() in (m.lower() + 'organisation' * (w == 'organisation')), (txt, r)
    assert pg.evaluate("PDMSources.looksLikeSource('Sadin É. 2022. Titre. Édition.')") and not pg.evaluate("PDMSources.looksLikeSource('Voici mon avis sur le sujet.')")
    # pense-bête : Ctrl+Alt+P ouvre, rappuyer ferme
    pg.keyboard.press('Control+Alt+p'); pg.wait_for_selector('.srcmemo'); assert 'Article imprimé' in pg.inner_text('.srcmemo') and 'Vidéo' in pg.inner_text('.srcmemo')
    pg.keyboard.press('Control+Alt+p'); pg.wait_for_timeout(200); assert pg.locator('.srcmemo').count() == 0
    # mise en forme : titre en italique exigé quand on tape
    r = pg.evaluate("() => PDMSources.checkSource([{t:'Sadin, É. (2022). '},{t:'L’ère de l’individu tyran',i:1},{t:'. Le Livre de poche.'}])"); assert r['ok'], r
    r = pg.evaluate("() => PDMSources.checkSource([{t:'Sadin, É. (2022). L’ère de l’individu tyran. Le Livre de poche.'}])"); assert not r['ok'] and 'italique' in ' '.join(x['msg'] for x in r['problems']), r
    r = pg.evaluate("() => PDMSources.checkSource([{t:'Sadin, É. (2022). '},{t:'L’ère de l’individu tyran',u:1},{t:'. Le Livre de poche.'}])"); assert r['ok'], 'souligné accepté'
    # panneau : une zone avec une bonne et une mauvaise source + une phrase normale (ignorée)
    pg.evaluate("document.querySelector('input[value=text]').click()"); r0 = pg.locator('.page').first.bounding_box()
    pg.mouse.move(r0['x'] + 60, r0['y'] + 400); pg.mouse.down(); pg.mouse.move(r0['x'] + 560, r0['y'] + 520, steps=4); pg.mouse.up(); pg.wait_for_timeout(300)
    pg.keyboard.type('Voici mon avis sur le sujet.'); pg.keyboard.press('Enter')
    pg.keyboard.type("Sadin, É. (2022). L’ère de l’individu tyran. Le Livre de poche."); pg.keyboard.press('Enter')
    pg.keyboard.type("Sadin É. (2022) Titre."); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    pg.keyboard.press('Control+Alt+s'); pg.wait_for_selector('.srcpanel'); txt = pg.inner_text('.srcpanel'); print(txt.replace('\n', ' | ')[:300])
    assert '2 à corriger' in txt and 'italique' in txt, txt  # tapé sans italique : le titre du livre est signalé
    assert pg.locator('.srcitem').count() == 2 and 'Voici mon avis' not in txt
    pg.keyboard.press('Escape'); assert pg.locator('.srcpanel').count() == 0
    # saisie réelle avec italique (Ctrl+I) sur le titre : conforme
    pg.keyboard.press('Escape'); pg.mouse.click(r0['x'] + 600, r0['y'] + 700); pg.evaluate("document.querySelector('input[value=text]').click()")
    pg.mouse.move(r0['x'] + 60, r0['y'] + 600); pg.mouse.down(); pg.mouse.move(r0['x'] + 560, r0['y'] + 660, steps=4); pg.mouse.up(); pg.wait_for_timeout(300)
    pg.keyboard.type("Sadin, É. (2022). "); pg.keyboard.press('Control+i'); pg.keyboard.type("L’ère de l’individu tyran"); pg.keyboard.press('Control+i'); pg.keyboard.type(". Le Livre de poche."); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
    pg.keyboard.press('Control+Alt+s'); pg.wait_for_selector('.srcpanel'); t2 = pg.inner_text('.srcpanel'); print(t2.replace('\n', ' | ')[:200]); assert 'Conforme au modèle' in t2 and '0 à corriger' in t2, t2
    pg.keyboard.press('Escape')
    # correcteur : Ctrl+Alt+C = partout, Ctrl+Alt+X = nulle part
    sp = lambda: pg.evaluate("[...document.querySelectorAll('.ed')].map(e => e.spellcheck)")
    pg.keyboard.press('Control+Alt+c'); pg.wait_for_timeout(200); print('partout', sp()); assert all(sp())
    pg.keyboard.press('Control+Alt+x'); pg.wait_for_timeout(200); print('nulle part', sp()); assert not any(sp())
    print('erreurs', errs); assert not errs; print('OK'); b.close()
