"""Clavier : détection automatique (FR / BE / QWERTY), table des chiffres selon la disposition, touche « ? », réglage manuel, repli par apprentissage."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from pdmh import *

FR = {'KeyQ': 'a', 'KeyA': 'q', 'Digit6': '-', 'Digit8': '_', 'Digit1': '&'}
BE = {'KeyQ': 'a', 'KeyA': 'q', 'Digit6': '§', 'Digit8': '!', 'Digit1': '&'}
US = {'KeyQ': 'q', 'KeyA': 'a', 'Digit6': '6', 'Digit8': '8', 'Digit1': '1'}

fresh()
with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(layout):
        ctx = br.new_context(viewport={'width': 1366, 'height': 768})
        if layout is None: ctx.add_init_script("Object.defineProperty(navigator, 'keyboard', { value: undefined, configurable: true })")
        else: ctx.add_init_script("Object.defineProperty(navigator, 'keyboard', { value: { getLayoutMap: async () => new Map(%s) }, configurable: true });" % json.dumps(list(layout.items())))
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(B); pg.wait_for_timeout(1500); return pg
    ev = lambda pg, code, key, shift=False: pg.evaluate("([c,k,s]) => PDMKeys && (()=>{ const e = new KeyboardEvent('keydown',{code:c,key:k,shiftKey:s,bubbles:true}); window.dispatchEvent(e); return 1 })()", [code, key, shift])

    # 1) détection automatique
    for layout, name, want in ((FR, 'FR', 'fr'), (BE, 'BE', 'be'), (US, 'US', 'qwerty')):
        pg = page(layout); got = pg.evaluate("PDMKeys.detected()"); print(name, '->', got); assert got == want and pg.evaluate("PDMKeys.layout()") == want
        row = pg.evaluate("PDMKeys.digitRow()")
        if want == 'be': assert row['Digit6'] == '§' and row['Digit8'] == '!', row
        if want == 'fr': assert row['Digit6'] == '-' and row['Digit8'] == '_', row
        if want == 'qwerty': assert row is None
        assert pg.evaluate("PDMKeys.isHelpKey({code:'Comma', key:','})") == (want != 'qwerty')
        assert pg.evaluate("PDMKeys.isHelpKey({code:'Slash', key:'/', shiftKey:true})") == (want == 'qwerty')
        assert pg.evaluate("PDMKeys.digit({code:'Digit7', key:'è'})") == '7'
        pg.context.close()

    # 2) réglage manuel prioritaire, affichage dans Réglages
    pg = page(BE)
    pg.evaluate("prefs.kbLayout = 'fr'; savePrefs(); applyPrefs()"); assert pg.evaluate("PDMKeys.layout()") == 'fr'
    pg.evaluate("prefs.kbLayout = 'auto'; savePrefs(); applyPrefs()"); assert pg.evaluate("PDMKeys.layout()") == 'be'
    info = pg.evaluate("document.getElementById('kbInfo').textContent"); print('réglages :', info); assert 'Belge' in info and 'détecté' in info
    pg.evaluate("document.querySelector('#kbSeg [data-kb=fr]').click()"); assert pg.evaluate("PDMKeys.layout()") == 'fr' and 'choisi' in pg.evaluate("document.getElementById('kbInfo').textContent")
    pg.evaluate("document.querySelector('#kbSeg [data-kb=auto]').click()"); assert pg.evaluate("PDMKeys.layout()") == 'be'
    pg.context.close()

    # 3) sans l'API du navigateur : la disposition est apprise des touches tapées
    pg = page(None); pg.evaluate("localStorage.removeItem('pdm.kbDetected')")
    ev(pg, 'KeyQ', 'a'); ev(pg, 'Digit6', '§'); print('appris :', pg.evaluate("PDMKeys.detected()")); assert pg.evaluate("PDMKeys.detected()") == 'be'
    ev(pg, 'KeyQ', 'q'); assert pg.evaluate("PDMKeys.detected()") == 'qwerty'
    ev(pg, 'KeyQ', 'a'); ev(pg, 'Digit6', '-'); assert pg.evaluate("PDMKeys.detected()") == 'fr'
    print('erreurs', errs); assert not errs; print('OK'); br.close()
