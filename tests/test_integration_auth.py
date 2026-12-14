"""DeepWell parle à PDM de serveur à serveur avec la clé d'intégration : les routes de la saisie rapide doivent l'accepter
(elles avaient été oubliées dans la liste des routes « par clé » : DeepWell recevait « Connexion requise »)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DOCS_DIR", "/tmp/pdmdocs_unit")
import app as A
from tests.quickfix import make

PATHS = [("/api/integration/journal", {}), ("/api/integration/quick", {"line": "ven EN x", "user_id": "u1", "user_role": "admin"}),
         ("/api/integration/quick-days", {"days_line": "ven", "user_id": "u1", "user_role": "admin"})]


def test_quick_routes_use_the_integration_key(monkeypatch):
    monkeypatch.setattr(A, "AUTH_ENABLED", True)
    c = A.app.test_client()
    key = A.integration_key()
    for path, body in PATHS:
        assert c.post(path, json=body).status_code == 401, path                       # sans clé : refusé
        assert c.post(path, json=body, headers={"X-PDM-Key": "mauvaise"}).status_code == 401, path
        A._FAILS.clear()  # les essais ratés ci-dessus déclenchent le blocage temporaire : on repart de zéro
        r = c.post(path, json=body, headers={"X-PDM-Key": key})
        assert r.status_code != 401 and "Connexion requise" not in r.get_data(as_text=True), (path, r.status_code, r.get_data(as_text=True))


def test_quick_end_to_end_with_key(monkeypatch, tmp_path):
    monkeypatch.setattr(A, "AUTH_ENABLED", True); A._FAILS.clear()
    c = A.app.test_client(); h = {"X-PDM-Key": A.integration_key()}
    space = A.space_for("u7", "admin")
    make(str(space / "JDC test.pdf"))
    try:
        r = c.post("/api/integration/quick", json={"line": "14/12/2026 MATH test", "today": "2026-12-14", "user_id": "u7", "user_role": "admin"}, headers=h)
        assert r.status_code == 200 and r.get_json()["ok"] and r.get_json()["doc"] == "JDC test.pdf", r.get_data(as_text=True)
        d = c.post("/api/integration/quick-days", json={"days_line": "14/12", "today": "2026-12-14", "user_id": "u7", "user_role": "admin"}, headers=h).get_json()
        assert d["days"][0]["courses"][0]["key"] == "MATH", d
        j = c.post("/api/integration/journal", json={"user_id": "u7", "user_role": "admin"}, headers=h).get_json()
        assert j["doc"] == "JDC test.pdf" and "JDC test.pdf" in j["docs"], j
    finally:
        for f in space.glob("JDC test.pdf*"): f.unlink()
        pj = space / ".projects" / "JDC test.pdf.json"
        if pj.exists(): pj.unlink()
