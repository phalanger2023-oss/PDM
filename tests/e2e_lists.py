"""Listes (« - », « 1. », Entrée, Tab, Ctrl+Maj+8/7) et mise en page (Ctrl+Maj+L/E/R) dans une zone de texte du PDF."""
import sys; sys.path.insert(0, 'tests')
from pdmh import *
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 1300, 'height': 900}); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    fresh(); open_doc(pg)
    pg.evaluate("document.querySelector('input[value=text]').click()"); b = pg.locator('.page').first.bounding_box()
    pg.mouse.move(b['x'] + 150, b['y'] + 650); pg.mouse.down(); pg.mouse.move(b['x'] + 450, b['y'] + 720, steps=5); pg.mouse.up(); pg.wait_for_timeout(300)
    ed = pg.locator('.ed').first
    txt = lambda: ed.evaluate("e=>e.innerText.replace(/\\u00a0/g,' ')")
    k = pg.keyboard
    k.type('- un'); k.press('Enter'); k.type('deux'); k.press('Enter'); k.press('Enter')   # 2e Entrée sur puce vide : on sort
    k.type('fin'); t = txt(); print(repr(t)); assert t.startswith('• un\n• deux\n') and t.rstrip().endswith('fin') and '• \n' not in t and '• fin' not in t, t
    # Tab sur un élément, puis Maj+Tab
    k.press('Control+a'); k.press('Delete'); k.type('* a'); k.press('Tab'); t = txt(); print(repr(t)); assert t.startswith('    – a'), t
    k.press('Shift+Tab'); t = txt(); assert t.startswith('• a'), t
    # numérotée
    k.press('Control+a'); k.press('Delete'); k.type('1. x'); k.press('Enter'); k.type('y'); k.press('Enter'); k.type('z'); t = txt(); print(repr(t)); assert t.startswith('1. x\n2. y\n3. z'), t
    # Retour arrière juste après la puce
    k.press('Control+a'); k.press('Delete'); k.type('- q'); k.press('Home'); k.press('Delete') if False else None
    k.press('Control+a'); k.press('Delete'); k.type('- '); k.press('Backspace'); assert txt().strip() == '', repr(txt())
    # Ctrl+Maj+8 / 7 sur plusieurs paragraphes, puis retrait
    k.type('aa'); k.press('Shift+Enter') if False else k.press('Enter'); k.type('bb'); k.press('Control+a')
    k.press('Control+Shift+8'); t = txt(); print(repr(t)); assert t.startswith('• aa\n• bb'), t
    k.press('Control+Shift+7'); t = txt(); assert t.startswith('1. aa\n2. bb'), t
    k.press('Control+Shift+7'); t = txt(); assert t.startswith('aa\nbb'), t
    # alignement
    for key, a in (('E', 1), ('R', 2), ('L', 0)):
        k.press('Control+Shift+' + key); pg.wait_for_timeout(100)
        got = pg.evaluate("(()=>{const t=textboxes.filter(x=>!x.deleted)[0];return t.align})()"); print(key, got); assert got == a, (key, got)
    # titres
    k.press('Control+a'); k.press('Delete'); k.type('# Gros'); k.press('Enter'); k.type('## Moyen'); k.press('Enter'); k.type('normal'); k.press('Enter'); k.type('### petit')
    P = lambda: pg.evaluate("readParas(document.querySelector('.ed')).map(p=>p.map(r=>[r.t,r.h||0,r.b||0]))")
    got = P(); print(got); assert got == [[['Gros',1,1]], [['Moyen',2,1]], [['normal',0,0]], [['petit',3,1]]], got
    assert pg.evaluate("[...document.querySelectorAll('.ed [data-h]')].map(e=>e.getBoundingClientRect().height).every(h=>h>0)")
    k.press('Control+Shift+0'); got = P(); assert got[-1] == [['petit',0,0]], got   # dernier paragraphe : texte normal
    k.press('Home'); k.press('Control+Shift+2'); got = P(); assert got[-1] == [['petit',2,1]], got
    k.press('Backspace'); got = P(); assert got[-1] == [['petit',0,0]], got
    # clavier virtuel : l'espace arrive sans keydown (insert_text) -> la puce et le titre marchent quand même
    k.press('Control+a'); k.press('Delete'); k.type('-'); k.insert_text(' '); k.type('v'); t = txt(); assert t.startswith('• v'), repr(t)
    k.press('Control+a'); k.press('Delete'); k.type('##'); k.insert_text(' '); k.type('w'); got = P(); assert got[0] == [['w', 2, 1]], got
    # zone seulement sélectionnée (pas en édition) : Ctrl+Maj+E / R / L aligne aussi
    pg.evaluate("document.activeElement.blur()"); assert pg.evaluate("!!selected"), 'zone non sélectionnée'
    k.press('Control+Shift+E'); assert pg.evaluate("selected.align") == 1
    k.press('Control+Shift+R'); assert pg.evaluate("selected.align") == 2
    k.press('Control+Shift+L'); assert pg.evaluate("selected.align") == 0
    assert not errs, errs
    print("OK")
