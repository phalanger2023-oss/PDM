from playwright.sync_api import sync_playwright
B='http://127.0.0.1:5055'
def fresh():
    import urllib.request
    urllib.request.urlopen(urllib.request.Request(B+'/api/docs/Test.pdf/project', method='DELETE'))
    import os, glob  # les réglages d'outils mémorisés par document ne doivent pas fuir d'un test à l'autre
    for f in glob.glob(os.path.join(os.environ.get('DOCS_DIR', '/tmp/pdmdocs'), '.brouillons', 'Test.meta.json')): os.remove(f)

def open_doc(pg, name='Test.pdf'):
    pg.goto(B+'/#/'+name); pg.wait_for_selector('.page', timeout=15000); pg.wait_for_timeout(800)
