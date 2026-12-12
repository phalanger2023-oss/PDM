"""PDM ne fonctionne qu'avec un compte DeepWell dès que DeepWell est relié."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DOCS_DIR", "/tmp/pdmdocs_unit")
import app as A

def _client(linked, monkeypatch):
    monkeypatch.setattr(A, "AUTH_ENABLED", True)
    monkeypatch.setattr(A, "deepwell_url", lambda: "http://dw.example" if linked else "")
    return A.app.test_client()

def test_local_login_refused_when_linked(monkeypatch):
    c = _client(True, monkeypatch)
    r = c.post("/api/login", json={"username": A.AUTH_USER, "password": "x"}); assert r.status_code == 403
    assert c.get("/login?local=1").status_code == 302 and "dw.example" in c.get("/login?local=1").headers["Location"]
    assert c.get("/api/docs").status_code == 401

def test_local_session_cut_when_linked(monkeypatch):
    c = _client(True, monkeypatch)
    with c.session_transaction() as s: s["u"], s["v"] = A.AUTH_USER, A.PW_VERSION
    assert c.get("/api/docs").status_code == 401
    with c.session_transaction() as s: s["dw"] = {"id": "u1", "name": "N", "role": "user"}; s["dwt"] = __import__("time").time()
    assert c.get("/api/userprefs").status_code == 200

def test_local_login_still_possible_before_link(monkeypatch):
    c = _client(False, monkeypatch)
    assert c.get("/login").status_code == 200
