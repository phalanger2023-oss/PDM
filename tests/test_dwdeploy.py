"""Console de PDM « /update all » : PDM relaie vers DeepWell (clé d'intégration + identifiant du compte), réservé à l'administrateur."""
import os, sys, json, time, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DOCS_DIR", "/tmp/pdmdocs_unit")
import app as A

SEEN = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _go(self):
        n = int(self.headers.get("Content-Length") or 0)
        SEEN.append((self.command, self.path, self.headers.get("X-PDM-Key"), self.rfile.read(n).decode() if n else ""))
        if "refuse" in self.path: code, body = 403, {"error": "Réservé au propriétaire de l’instance"}
        else: code, body = 200, {"apps": {}, "ok": True}
        b = json.dumps(body).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    do_GET = do_POST = _go


def test_relay(monkeypatch):
    srv = HTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(A, "deepwell_url", lambda: f"http://127.0.0.1:{srv.server_port}")
    c = A.app.test_client()
    # pas de compte DeepWell : la commande n'existe pas
    assert c.get("/api/dwdeploy/status").status_code == 404
    with c.session_transaction() as s: s["dw"] = {"id": "u9", "name": "x", "role": "user"}; s["dwt"] = time.time()
    assert c.get("/api/dwdeploy/status").status_code == 404 and not SEEN  # simple utilisateur : rien n'est envoyé
    with c.session_transaction() as s: s["dw"] = {"id": "u9", "name": "x", "role": "admin"}
    assert c.get("/api/dwdeploy/status").get_json()["ok"]
    assert c.get("/api/dwdeploy/jobs/12").status_code == 200
    r = c.post("/api/dwdeploy/request", json={"app": "pdm", "action": "rollback", "user_id": "autre"})
    assert r.status_code == 200
    m, path, key, body = SEEN[-1]
    assert m == "POST" and path.endswith("/api/integration/deploy/request?user_id=u9") and key == A.integration_key()
    assert json.loads(body) == {"app": "pdm", "action": "auto"}  # l'action est toujours choisie par DeepWell, jamais par le navigateur
    srv.shutdown()
