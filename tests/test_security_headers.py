"""En-têtes de protection : présents partout, sans casser l'affichage normal ni l'intégration avec DeepWell."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DOCS_DIR", "/tmp/pdmdocs_unit")
import app as A


def test_security_headers_everywhere():
    c = A.app.test_client()
    for path in ("/", "/login", "/api/health", "/static/login.html"):
        h = c.get(path).headers
        assert h["X-Content-Type-Options"] == "nosniff", path
        assert h["Referrer-Policy"] == "same-origin" and "camera=()" in h["Permissions-Policy"], path
        assert "frame-ancestors 'self' https://deepwell.louisharicuisine.com" in h["Content-Security-Policy"], path
        assert "X-Frame-Options" not in h, path
        assert "Strict-Transport-Security" not in h, "pas de HSTS en http"
    assert "max-age" in c.get("/login", headers={"X-Forwarded-Proto": "https"}).headers["Strict-Transport-Security"]
