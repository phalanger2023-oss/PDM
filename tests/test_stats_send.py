"""PDM envoie à DeepWell des événements anonymes (code court, type, nombre) : jamais le nom du document."""
import os, sys, time, json, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DOCS_DIR", "/tmp/pdmdocs_unit")
import app as A

def test_events(monkeypatch):
    got = []
    def fake(uid, base, events): got.append((uid, base, events))
    monkeypatch.setattr(A, "_stat_send", fake)
    monkeypatch.setattr(A, "deepwell_url", lambda: "http://dw.example")
    monkeypatch.setattr(A, "AUTH_ENABLED", True)
    ctx = A.app.test_request_context("/"); ctx.push()
    from flask import session
    session["dw"] = {"id": "u1", "name": "N", "role": "user"}; session["dwt"] = time.time()
    name = "secret-contrat.pdf"
    A.stat_event("open", name); time.sleep(.2)
    A.stat_event("save", name, 3); time.sleep(.2)
    A.stat_event("save", name, 5); time.sleep(.2)  # espacé : pas d'envoi immédiat
    assert len(got) == 2, got
    assert got[0][2][0]["kind"] == "open" and got[1][2][0] == {"kind": "save", "doc": got[0][2][0]["doc"], "n": 3}
    assert "secret" not in json.dumps(got) and len(got[0][2][0]["doc"]) == 12
    assert A._stat_last[got[0][2][0]["doc"]][2] == 5  # le dernier nombre part avec l'envoi différé
    for v in A._stat_last.values():
        if v[1]: v[1].cancel()
    ctx.pop()

def test_nothing_when_unlinked(monkeypatch):
    got = []
    monkeypatch.setattr(A, "_stat_send", lambda *a: got.append(a))
    monkeypatch.setattr(A, "deepwell_url", lambda: "")
    with A.app.test_request_context("/"): A.stat_event("open", "x.pdf")
    time.sleep(.2)
    assert not got

def test_hook_on_routes(monkeypatch):
    got = []
    monkeypatch.setattr(A, "_stat_send", lambda uid, base, ev: got.append(ev[0]))
    monkeypatch.setattr(A, "deepwell_url", lambda: "http://dw.example")
    c = A.app.test_client()
    with c.session_transaction() as s: s["dw"] = {"id": "u2", "name": "N", "role": "user"}; s["dwt"] = time.time()
    import pymupdf
    d = pymupdf.open(); d.new_page(); data = d.tobytes()
    import io
    r = c.post("/api/docs", data={"file": (io.BytesIO(data), "stat-test.pdf")}, content_type="multipart/form-data")
    assert r.status_code == 200, r.data; name = r.get_json()["name"]
    c.get(f"/api/docs/{name}/project"); time.sleep(.3)
    kinds = [e["kind"] for e in got]
    assert "add" in kinds and "open" in kinds, got
    assert name not in json.dumps(got)
    c.delete(f"/api/docs/{name}")
