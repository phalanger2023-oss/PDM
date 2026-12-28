"""Prototype local d'annotation de PDF.

Le serveur Python fait quatre choses :
  1. servir la page web (dossier static/)
  2. tenir une bibliothèque de PDF dans le dossier « Mes documents » (ouvrir, enregistrer, renommer)
  3. relire les annotations déjà présentes dans un PDF
  4. écrire vos annotations (surlignages, notes, zones de texte, formes) dans le PDF
"""
import base64
import hashlib
import hmac
import gzip
import io
import copy
import json
import os
import re
import secrets
import threading
import time
import zipfile
import datetime
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote, urlparse

import pymupdf  # PyMuPDF : la bibliothèque qui lit et modifie les PDF
from flask import Flask, Response, abort, g, has_request_context, jsonify, redirect, request, send_file, send_from_directory, session

import pdfedit as pe
import quick
import textdocs
from releases import RELEASES, VERSION  # moteur de texte riche et d'édition du contenu natif

BASE = Path(__file__).parent
# Réglages par variables d'environnement (utile sur le serveur ; en local, les valeurs par défaut suffisent) :
#   DOCS_DIR      dossier des documents (défaut : « Mes documents » à côté du programme)
#   ENVIRONMENT   "production" sur le serveur (désactive le mode debug)
#   BEHIND_PROXY  "1" derrière Traefik : l'adresse et le https réels viennent des en-têtes du proxy
ENVIRONMENT = os.environ.get("ENVIRONMENT", "development")
ROOT_DOCS = Path(os.environ.get("DOCS_DIR") or BASE / "Mes documents")  # dossier racine des documents (espace du premier administrateur + fichiers communs)
ROOT_DOCS.mkdir(parents=True, exist_ok=True)


class _UserDir:
    """Chemin qui pointe vers l'espace de la personne connectée (chaque compte DeepWell a le sien) ; hors requête : le dossier racine.
    Se comporte comme un Path (on peut faire DOCS / "x.pdf", DOCS.glob(...), etc.)."""
    def __init__(self, sub=""):
        self.sub = sub

    def _p(self):
        base = g.get("docs_dir") if has_request_context() else None
        base = base or ROOT_DOCS
        return base / self.sub if self.sub else base

    def __getattr__(self, name):
        return getattr(self._p(), name)

    def __truediv__(self, other):
        return self._p() / other

    def __fspath__(self):
        return os.fspath(self._p())

    def __str__(self):
        return str(self._p())


DOCS = _UserDir()
# Le PDF d'origine n'est modifié que par les opérations sur les pages (tourner, dupliquer, supprimer : copie de sécurité faite avant). Votre travail en cours est un « brouillon » enregistré à part,
# automatiquement ; le PDF final n'est fabriqué que quand vous le téléchargez.
PROJECTS = _UserDir(".brouillons")  # un fichier .json par document (vos modifications en cours)
CACHE = _UserDir(".cache")          # miniatures de la page d'accueil (recalculables à tout moment)

DOSSIERS = _UserDir(".dossiers.json")          # nom du document -> {"dossier": "année/matière/chapitre", "source": "deepwell:…"}
CLE_FILE = ROOT_DOCS / ".cle_integration"        # clé secrète qui autorise DeepWell à déposer des documents (voir plus bas)

app = Flask(__name__, static_folder="static", static_url_path="/static")
ROOT_STATIC = Path(app.static_folder)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024  # 100 Mo maximum

if os.environ.get("BEHIND_PROXY") == "1":
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# ---------------------------------------------------------------- Connexion (un seul compte)
# Réglages (dans le fichier .env du serveur ; voir outils/mot_de_passe.py) :
#   AUTH_USER     identifiant
#   AUTH_HASH     mot de passe haché (bcrypt) — jamais le mot de passe lui-même
#   SECRET_KEY    clé qui signe le cookie de connexion (longue, aléatoire, secrète)
#   SESSION_DAYS  durée de la connexion mémorisée (défaut : 90 jours)
# Sans AUTH_HASH, la connexion est désactivée : pratique en local, INTERDIT en production (voir plus bas).
AUTH_USER = os.environ.get("AUTH_USER", "")
AUTH_HASH = os.environ.get("AUTH_HASH", "").strip().strip("'\"")
AUTH_ENABLED = bool(AUTH_HASH)
SESSION_DAYS = int(os.environ.get("SESSION_DAYS", "90"))

if ENVIRONMENT == "production" and not (AUTH_HASH and AUTH_USER and os.environ.get("SECRET_KEY")):
    raise RuntimeError(
        "En production, AUTH_USER, AUTH_HASH et SECRET_KEY sont obligatoires : le site refuse de démarrer "
        "sans mot de passe. Générez-les avec « python outils/mot_de_passe.py » (voir DEPLOIEMENT.md)."
    )

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    PERMANENT_SESSION_LIFETIME=timedelta(days=SESSION_DAYS),  # la durée se prolonge à chaque visite
    SESSION_COOKIE_HTTPONLY=True,       # le cookie est invisible pour le JavaScript de la page
    SESSION_COOKIE_SAMESITE="Lax",      # il n'est pas envoyé par un autre site (protège des requêtes forgées)
    SESSION_COOKIE_SECURE=(ENVIRONMENT == "production"),  # uniquement en https sur le serveur
    SESSION_COOKIE_NAME="annotateur_session",
)
# Changer le mot de passe déconnecte tout le monde : la session retient une empreinte de l'ancien hachage
PW_VERSION = hashlib.sha256(AUTH_HASH.encode()).hexdigest()[:16]

_FAILS = {}  # adresse IP -> instants des échecs récents (limite les essais répétés)
MAX_FAILS, FAIL_WINDOW = 5, 15 * 60


def _too_many_fails(ip):
    now = time.time()
    recent = [t for t in _FAILS.get(ip, []) if now - t < FAIL_WINDOW]
    if recent:
        _FAILS[ip] = recent
    else:
        _FAILS.pop(ip, None)
    return len(recent) >= MAX_FAILS


def _password_ok(password):
    try:
        import bcrypt
        raw = password.encode()
        if len(raw) > 72:
            return False
        return bcrypt.checkpw(raw, AUTH_HASH.replace("$2y$", "$2b$", 1).encode())
    except Exception:
        return False


SSO_DAYS = 3  # une connexion venue de DeepWell est revérifiée (un aller-retour invisible si DeepWell est toujours connecté) au bout de ce délai


def _dw_session():
    """Les infos du compte DeepWell connecté (id, nom, rôle), si la session vient de DeepWell et n'est pas trop ancienne."""
    d = session.get("dw")
    if isinstance(d, dict) and d.get("id") and time.time() - float(session.get("dwt", 0)) < SSO_DAYS * 86400:
        return d
    return None


def _local_login_allowed():
    """PDM ne fonctionne qu'avec un compte DeepWell dès que DeepWell est relié (la connexion locale ne sert qu'avant la liaison, ou si PDM_LOCAL_LOGIN=1)."""
    return not deepwell_url() or os.environ.get("PDM_LOCAL_LOGIN") == "1"


def _logged_in():
    return (session.get("u") == AUTH_USER and session.get("v") == PW_VERSION and _local_login_allowed()) or bool(_dw_session())


# ---- Espaces : chaque compte DeepWell a ses propres documents. Le premier administrateur qui se connecte reprend les documents
# déjà présents (dossier racine) ; ensuite chaque compte a son dossier .espaces/<identifiant>. La connexion locale de secours = espace racine.
OWNER_FILE = ROOT_DOCS / ".proprio"
LINK_FILE = ROOT_DOCS / ".deepwell_url"


def space_for(uid, role):
    uid = re.sub(r"[^A-Za-z0-9_-]", "", str(uid or ""))[:80]
    if not uid:
        return ROOT_DOCS
    try:
        owner = OWNER_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        owner = ""
    if not owner and role == "admin":
        OWNER_FILE.write_text(uid, encoding="utf-8")
        owner = uid
    if uid == owner:
        return ROOT_DOCS
    d = ROOT_DOCS / ".espaces" / uid
    d.mkdir(parents=True, exist_ok=True)
    return d


def deepwell_url():
    """Adresse de DeepWell (communiquée par DeepWell lui-même, avec la clé d'intégration) ; vide = connexion locale seulement."""
    try:
        u = LINK_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return u if re.match(r"^https?://[^\s/]+$", u) else ""


@app.before_request
def pick_space():
    d = _dw_session()
    if d:
        g.docs_dir = space_for(d["id"], d.get("role"))


def read_dossiers():
    try:
        d = json.loads(DOSSIERS.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write_dossiers(d):
    tmp = DOSSIERS.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DOSSIERS)


# ---- Arborescence : dossiers imbriqués, façon écran d'accueil. Un dossier = un chemin « A/B/C » ; les dossiers vides sont notés dans .arbo.json.
ARBO = _UserDir(".arbo.json")
ROOT_SCOLAIRE = "Scolaire"  # dossier où DeepWell range les cours (année / matière / chapitre)


def norm_path(s):
    parts = [re.sub(r"\s+", " ", x).strip()[:80] for x in re.split(r"[/\\]", str(s or ""))]
    return "/".join(x for x in parts if x and x not in (".", ".."))[:300]


def read_arbo():
    try:
        d = json.loads(ARBO.read_text(encoding="utf-8"))
        return sorted({norm_path(x) for x in d.get("folders", []) if norm_path(x)}) if isinstance(d, dict) else []
    except (OSError, ValueError):
        return []


def write_arbo(folders):
    tmp = ARBO.with_suffix(".tmp")
    tmp.write_text(json.dumps({"folders": sorted(set(folders))}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ARBO)


def remember(path):
    """Un dossier qui contient (ou contenait) des documents reste affiché même vide : on le note."""
    path = norm_path(path)
    if path and path not in read_arbo():
        write_arbo(read_arbo() + [path])


def ancestors(path):
    parts = path.split("/") if path else []
    return ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]


def all_folders():
    """Tous les dossiers : ceux créés à la main, leurs parents, et ceux où se trouve au moins un document."""
    out = set()
    for f in read_arbo():
        out.update(ancestors(f))
    for info in read_dossiers().values():
        out.update(ancestors(norm_path(info.get("dossier", ""))))
    return out


def rewrite_paths(fn):
    """Applique fn(chemin) -> nouveau chemin (ou None pour retirer) aux dossiers notés et au dossier de chaque document."""
    write_arbo([n for n in (fn(f) for f in read_arbo()) if n])
    m = read_dossiers()
    for info in m.values():
        if "dossier" in info:
            info["dossier"] = fn(norm_path(info["dossier"])) or ""
    write_dossiers(m)


def migrate_dossiers():
    """Une fois au démarrage : séparateurs « / » uniformes, documents de DeepWell sous « Scolaire », le dossier « Scolaire » existe."""
    m = read_dossiers()
    for info in m.values():
        d = norm_path(info.get("dossier", ""))
        if str(info.get("source", "")).startswith("deepwell:") and d and d.split("/")[0] != ROOT_SCOLAIRE:
            d = f"{ROOT_SCOLAIRE}/{d}"
        info["dossier"] = d
        remember(d)
    write_dossiers(m)
    if ROOT_SCOLAIRE not in read_arbo():
        write_arbo(read_arbo() + [ROOT_SCOLAIRE])


def integration_key(new=False):
    """La clé d'intégration (créée au premier besoin). Elle ne sert qu'à DeepWell, jamais à se connecter au site."""
    if new or not CLE_FILE.exists():
        CLE_FILE.write_text(secrets.token_urlsafe(32), encoding="utf-8")
        try:
            os.chmod(CLE_FILE, 0o600)
        except OSError:
            pass
    return CLE_FILE.read_text(encoding="utf-8").strip()


def _key_ok(ip):
    """Vérifie l'en-tête X-PDM-Key (comparaison à temps constant) ; trop d'échecs d'une même adresse = blocage temporaire."""
    if _too_many_fails(ip):
        return False
    given = request.headers.get("X-PDM-Key", "")
    if given and hmac.compare_digest(given.encode(), integration_key().encode()):
        return True
    _FAILS.setdefault(ip, []).append(time.time())
    return False


@app.before_request
def require_login():
    if not AUTH_ENABLED:
        return None
    # Une requête qui modifie quelque chose doit venir de ce site même (et pas d'une autre page web)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("Origin")
        if origin and urlparse(origin).netloc != request.host:
            abort(403)
    p = request.path
    if p in ("/api/integration/ping", "/api/integration/docs", "/api/integration/logo", "/api/integration/link", "/api/integration/credits",
             "/api/integration/journal", "/api/integration/quick", "/api/integration/quick-days"):  # DeepWell (de serveur à serveur) : clé secrète au lieu du cookie
        return None if _key_ok(request.remote_addr or "?") else (jsonify(error="Clé d'intégration refusée"), 401)
    if p in ("/login", "/api/login", "/api/me", "/healthz", "/sso/callback", "/sw.js", "/offline-manifest.json") or p.startswith("/static/"):
        return None
    if _logged_in():
        return None
    if p.startswith("/api/"):
        return jsonify(error="Connexion requise"), 401
    return redirect("/login")

# ---------- Compression et cache des fichiers du site ----------
_GZ = {}  # (chemin, date, taille) -> version compressée des fichiers statiques (JS/CSS/HTML), calculée une seule fois
_GZ_TYPES = ("text/", "application/javascript", "application/json", "image/svg+xml")


# ---------- Statistiques envoyées à DeepWell (jamais de nom ni de contenu : un code court, le type d'action et un nombre) ----------
_STAT_KEYS = ("highlights", "notes", "textboxes", "shapes", "natives", "nimages")
_stat_lock = threading.Lock()
_stat_last = {}  # code du document -> (instant du dernier envoi, minuteur d'envoi en attente, dernier nombre)


def _stat_code(name):
    """Code court et non réversible d'un document (sans la clé d'intégration, on ne peut pas le recalculer)."""
    return hashlib.sha256((name + integration_key()).encode("utf-8")).hexdigest()[:12]


def _stat_send(user_id, base, events):
    import urllib.request
    try:
        req = urllib.request.Request(f"{base}/api/integration/pdm-stats", data=json.dumps({"user_id": user_id, "events": events}).encode(),
                                     method="POST", headers={"X-PDM-Key": integration_key(), "X-DW": "1", "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=4).read()
    except Exception:
        pass  # les statistiques ne doivent jamais gêner le travail


def stat_event(kind, name, n=0):
    """Envoie un événement à DeepWell en arrière-plan (rien si PDM n'est pas relié). Les enregistrements sont espacés de 2 minutes par document."""
    try:
        d, base = _dw_session(), deepwell_url()
        if not d or not base:
            return
        uid, code = d["id"], _stat_code(name)
        ev = {"kind": kind, "doc": code, "n": int(n)}
        if kind != "save":
            threading.Thread(target=_stat_send, args=(uid, base, [ev]), daemon=True).start()
            return
        now = time.time()
        with _stat_lock:
            last, timer, _ = _stat_last.get(code, (0, None, 0))
            if now - last >= 120:
                _stat_last[code] = (now, None, n)
                threading.Thread(target=_stat_send, args=(uid, base, [ev]), daemon=True).start()
            else:
                if timer:
                    timer.cancel()
                t = threading.Timer(max(1.0, 120 - (now - last)), _stat_flush, args=(uid, base, code))
                t.daemon = True
                _stat_last[code] = (last, t, n)
                t.start()
    except Exception:
        pass


def _stat_flush(uid, base, code):
    with _stat_lock:
        last, _, n = _stat_last.get(code, (0, None, 0))
        _stat_last[code] = (time.time(), None, n)
    _stat_send(uid, base, [{"kind": "save", "doc": code, "n": int(n)}])


@app.after_request
def security_headers(resp):
    """En-têtes de protection du navigateur (le contenu n'est pas restreint : l'éditeur PDF a besoin de scripts de travail ; seul l'affichage dans un cadre l'est)."""
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("Content-Security-Policy", "frame-ancestors 'self' https://deepwell.louisharicuisine.com")  # affichable seulement par PDM lui-même et par DeepWell (pas de détournement de clics)
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()")
    if request.is_secure or request.headers.get("X-Forwarded-Proto") == "https":
        resp.headers.setdefault("Strict-Transport-Security", "max-age=15552000")  # 180 jours, sans les sous-domaines
    return resp


@app.after_request
def stats_hook(resp):
    try:
        if resp.status_code >= 300:
            return resp
        m, p = request.method, request.path
        parts = p.strip("/").split("/")
        if parts[:2] != ["api", "docs"]:
            return resp
        if m == "GET" and len(parts) == 4 and parts[3] == "project":
            stat_event("open", parts[2])
        elif m == "PUT" and len(parts) == 4 and parts[3] == "project":
            st = (request.get_json(silent=True) or {}).get("state") or {}
            stat_event("save", parts[2], sum(len(st[k]) for k in _STAT_KEYS if isinstance(st.get(k), list)))
        elif m == "POST" and len(parts) == 4 and parts[3] == "download":
            stat_event("download", parts[2])
        elif m == "POST" and len(parts) == 2:
            stat_event("add", (resp.get_json(silent=True) or {}).get("name") or "")
    except Exception:
        pass
    return resp


@app.after_request
def compress_and_cache(resp):
    p = request.path
    if p.startswith("/static/vendor/") and resp.status_code == 200:
        resp.headers["Cache-Control"] = "public, max-age=86400"  # PDF.js (version figée dans l'image) : 1 jour sans revalider
    if (resp.status_code != 200 or request.method != "GET" or resp.headers.get("Content-Encoding")
            or "gzip" not in request.headers.get("Accept-Encoding", "") or not (resp.mimetype or "").startswith(_GZ_TYPES)
            or "attachment" in resp.headers.get("Content-Disposition", "")):
        return resp
    static = p.startswith("/static/") or p in ("/", "/login")
    try:
        resp.direct_passthrough = False
        body = resp.get_data()
    except Exception:
        return resp
    if len(body) < 1024:
        return resp
    key = (p, len(body), hash(body)) if static else None
    z = _GZ.get(key) if key else None
    if z is None:
        z = gzip.compress(body, compresslevel=9 if static else 5, mtime=0)
        if key:
            if len(_GZ) >= 60:
                _GZ.pop(next(iter(_GZ)))
            _GZ[key] = z
    resp.set_data(z)
    resp.headers["Content-Encoding"] = "gzip"
    resp.headers["Content-Length"] = str(len(z))
    resp.vary.add("Accept-Encoding")
    return resp


# Types d'annotations gérés par ce site (les autres, par exemple les liens, ne sont jamais touchés)
MANAGED = [
    pymupdf.PDF_ANNOT_HIGHLIGHT, pymupdf.PDF_ANNOT_TEXT, pymupdf.PDF_ANNOT_FREE_TEXT,
    pymupdf.PDF_ANNOT_SQUARE, pymupdf.PDF_ANNOT_CIRCLE, pymupdf.PDF_ANNOT_LINE,
    pymupdf.PDF_ANNOT_POLYGON,  # seulement ceux créés ici (les triangles)
    pymupdf.PDF_ANNOT_INK,      # seulement ceux créés ici (le crayon)
]
# La mise en page est rangée dans chaque annotation sous cette étiquette, pour la retrouver
# exactement quand on rouvre le PDF.
TAG = "annotpdf:"
FONTS = {"helv", "tiro", "cour"} | set(pe.CUSTOM)  # sans empattement, serif, machine à écrire + polices livrées avec le site
BOX_SHAPES = {"rect", "ellipse", "triangle"}
SHAPES = BOX_SHAPES | {"line", "arrow", "pen"}
MAX_PEN_POINTS = 4000
DEFAULT_TEXT = {"font": "helv", "size": 14, "color": "#000000", "align": 0, "fill": None, "border": False, "lh": 1.2, "rot": 0}
DEFAULT_HL = "#ffe000"
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


# ---------- Petits outils ----------
def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_to_hex(c):
    return "#" + "".join(f"{round(v * 255):02x}" for v in c)


def safe_hex(h, default):
    return h if isinstance(h, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", h) else default


def clean_name(raw):
    """Nom de fichier propre pour Windows, toujours terminé par .pdf"""
    raw = (raw or "").strip()
    if raw.lower().endswith(".pdf"):
        raw = raw[:-4]
    raw = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", raw).strip(" .")[:120] or "document"
    if raw.upper() in RESERVED:
        raw = "_" + raw
    return raw + ".pdf"


def unique_name(name):
    """Si le nom existe déjà dans Mes documents, ajoute (2), (3)... pour ne rien écraser."""
    name = clean_name(name)
    stem = name[:-4]
    n = 1
    while (DOCS / name).exists():
        n += 1
        name = f"{stem} ({n}).pdf"
    return name


def doc_file(name):
    return DOCS / clean_name(name)


def project_file(name):
    return PROJECTS / (clean_name(name)[:-4] + ".json")


def meta_file(name):
    return PROJECTS / (clean_name(name)[:-4] + ".meta.json")


def thumb_file(name):
    return CACHE / (clean_name(name)[:-4] + ".png")


def read_project(name):
    """Le brouillon d'un document : {"rev": n, "saved": heure, "state": {...}}, ou None s'il n'y en a pas."""
    p = project_file(name)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json_atomic(path, obj):
    """Écrit d'abord dans un fichier temporaire puis le met en place : jamais de brouillon à moitié écrit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def meta_of(a):
    subject = a.info.get("subject", "")
    if subject.startswith(TAG):
        try:
            return json.loads(subject[len(TAG):])
        except ValueError:
            pass
    return None


# ---------- Lire les annotations d'un PDF ----------
def read_annotations(doc):
    highlights, notes, textboxes, shapes = [], [], [], []
    zc = 0  # rang d'empilement : l'ordre des annotations dans le PDF (la dernière est au-dessus)
    for page in doc:
        n = page.number + 1
        for a in page.annots(types=MANAGED):
            zc += 1
            kind = a.type[1]
            meta = meta_of(a)
            if kind == "Highlight":
                v = a.vertices or []
                rects = [list(pymupdf.Quad(*v[i:i + 4]).rect) for i in range(0, len(v) - 3, 4)]
                stroke = a.colors.get("stroke")
                highlights.append(transform_item({"page": n, "rects": rects or [list(a.rect)],
                                                  "color": rgb_to_hex(stroke) if stroke else DEFAULT_HL}, "h", page, False))
            elif kind == "Text":
                notes.append(transform_item({"page": n, "x": a.rect.x0, "y": a.rect.y0,
                                             "text": a.info.get("content", "")}, "n", page, False))
            elif kind == "FreeText":
                style = {**DEFAULT_TEXT, **{k: v for k, v in (meta or {}).items() if k in DEFAULT_TEXT}}
                r = a.rect
                if meta and "rect" in meta:  # position exacte mémorisée à l'enregistrement
                    r = pymupdf.Rect(meta["rect"])
                elif style["border"]:  # annotation venue d'ailleurs : le trait déborde d'un demi-point
                    r = pymupdf.Rect(r.x0 + 0.5, r.y0 + 0.5, r.x1 - 0.5, r.y1 - 0.5)
                paras = (meta or {}).get("paras") or pe.normalize_paras({"text": a.info.get("content", "")})
                tbx = transform_item({"page": n, "x0": r.x0, "y0": r.y0, "x1": r.x1, "y1": r.y1,
                                      "paras": paras, "z": zc, **style}, "t", page, False)
                if (meta or {}).get("math"):
                    tbx["math"] = True
                    tbx["autow"] = True
                textboxes.append(tbx)
            else:  # Square, Circle, Line, Polygon
                if kind in ("Polygon", "Ink") and not (meta and meta.get("kind") in ("triangle", "pen", "rect", "ellipse")):
                    continue  # un polygone ou un tracé venu d'ailleurs : on n'y touche pas
                if meta and "rect" in meta:
                    s = dict(meta)
                else:  # forme créée dans un autre logiciel : on en déduit l'essentiel
                    colors, r = a.colors, a.rect
                    s = {"kind": {"Square": "rect", "Circle": "ellipse"}.get(kind, "line"),
                         "stroke": rgb_to_hex(colors["stroke"]) if colors.get("stroke") else "#e03131",
                         "width": a.border.get("width") or 2,
                         "fill": rgb_to_hex(colors["fill"]) if colors.get("fill") else None,
                         "rect": [r.x0, r.y0, r.x1, r.y1]}
                    if kind == "Line":
                        v = a.vertices
                        if v and len(v) >= 2:
                            s["rect"] = [v[0][0], v[0][1], v[1][0], v[1][1]]
                        if a.line_ends and a.line_ends[1]:
                            s["kind"] = "arrow"
                x0, y0, x1, y1 = s["rect"]
                item = {"page": n, "kind": s["kind"], "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                        "stroke": s.get("stroke", "#e03131"), "width": s.get("width", 2),
                        "fill": s.get("fill"), "z": zc}
                if s["kind"] == "pen":
                    item["pts"] = s.get("pts") or []
                if s.get("rot"):
                    item["rot"] = s["rot"]
                shapes.append(transform_item(item, "s", page, False))
    return highlights, notes, textboxes, shapes


def clear_managed(doc):
    """Retire les annotations des types gérés (elles seront réécrites depuis le navigateur)."""
    for page in doc:
        for a in list(page.annots(types=MANAGED)):
            if a.type[1] in ("Polygon", "Ink") and not meta_of(a):
                continue
            page.delete_annot(a)


# ---------- Écrire les annotations dans un PDF ----------
def _rot_of(item):
    """Angle de rotation (degrés, sens horaire) borné à ]-180 ; 180], 0 si absent ou invalide."""
    try:
        r = float(item.get("rot") or 0)
    except (TypeError, ValueError):
        return 0.0
    if r != r or abs(r) > 100000:
        return 0.0
    r = (r + 180.0) % 360.0 - 180.0
    return round(r, 2) if abs(r) > 0.01 else 0.0


def _rotated_outline(kind, x0, y0, x1, y1, rot):
    import math
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if kind == "triangle":
        pts = [((x0 + x1) / 2, y0), (x1, y1), (x0, y1)]
    elif kind == "ellipse":
        rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
        pts = [(cx + rx * math.cos(2 * math.pi * i / 48), cy + ry * math.sin(2 * math.pi * i / 48)) for i in range(48)]
    else:
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))  # écran : y vers le bas, sens horaire
    return [pymupdf.Point(cx + (x - cx) * c - (y - cy) * sn, cy + (x - cx) * sn + (y - cy) * c) for x, y in pts]



# ---------- Pages tournées : l'écran travaille dans la page « vue » (tournée), le PDF dans la page non tournée ----------
def _mx(page, to_page):
    """Matrice de passage vue → page (to_page=True) ou page → vue ; None si la page n'est pas tournée."""
    if not page.rotation:
        return None
    return page.derotation_matrix if to_page else page.rotation_matrix


def _pt(m, x, y):
    q = pymupdf.Point(x, y) * m
    return q.x, q.y


def _box_like(item):
    return "paras" in item or item.get("kind") in BOX_SHAPES


def transform_item(item, kind, page, to_page):
    """Copie de l'élément (surlignage, note, zone, forme) exprimée dans l'autre repère. Les zones et formes à contour gardent
    leurs dimensions : seuls leur centre et leur angle changent."""
    m = _mx(page, to_page)
    if m is None:
        return item
    r = page.rotation
    it = dict(item)
    if kind == "h":
        rects = []
        for a in item.get("rects") or []:
            q = pymupdf.Rect(*a)
            rc = pymupdf.Rect(_pt(m, q.x0, q.y0), _pt(m, q.x1, q.y1)); rc.normalize()
            rects.append([rc.x0, rc.y0, rc.x1, rc.y1])
        it["rects"] = rects
    elif kind == "n":
        it["x"], it["y"] = _pt(m, float(item["x"]), float(item["y"]))
    elif _box_like(item):
        x0, y0, x1, y1 = (float(item[k]) for k in ("x0", "y0", "x1", "y1"))
        cx, cy = _pt(m, (x0 + x1) / 2, (y0 + y1) / 2)
        w, h = abs(x1 - x0), abs(y1 - y0)
        it.update(x0=cx - w / 2, x1=cx + w / 2, y0=cy - h / 2, y1=cy + h / 2)
        it["rot"] = _rot_of({"rot": float(item.get("rot") or 0) + (-r if to_page else r)})
    else:  # ligne, flèche, tracé : les points eux-mêmes
        it["x0"], it["y0"] = _pt(m, float(item["x0"]), float(item["y0"]))
        it["x1"], it["y1"] = _pt(m, float(item["x1"]), float(item["y1"]))
        if item.get("pts"):
            it["pts"] = [list(_pt(m, float(q[0]), float(q[1]))) for q in item["pts"] if isinstance(q, (list, tuple)) and len(q) >= 2]
    return it


def add_shape(page, s):
    kind = s.get("kind")
    if kind not in SHAPES:
        return
    stroke = safe_hex(s.get("stroke"), "#e03131")
    width = min(max(float(s.get("width", 2)), 0.5), 24)
    fill = safe_hex(s.get("fill"), None) if kind in BOX_SHAPES else None
    if kind == "pen":  # tracé à main levée : une suite de points
        pts = [(float(p[0]), float(p[1])) for p in (s.get("pts") or [])[:MAX_PEN_POINTS] if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) < 2:
            return
        pts = [(round(x, 1), round(y, 1)) for x, y in pts]
        a = page.add_ink_annot([pts])
        a.set_colors(stroke=hex_to_rgb(stroke))
        a.set_border(width=width)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        a.set_info(subject=TAG + json.dumps({"kind": "pen", "stroke": stroke, "width": width, "fill": None,
                                             "rect": [min(xs), min(ys), max(xs), max(ys)], "pts": pts}))
        a.update()
        return
    x0, y0, x1, y1 = (float(s[k]) for k in ("x0", "y0", "x1", "y1"))
    if kind in BOX_SHAPES:  # on range les coins : x0 < x1 et y0 < y1
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    rot = _rot_of(s)
    if rot and kind in BOX_SHAPES:  # forme tournée : polygone (les annotations carré / cercle ne tournent pas)
        a = page.add_polygon_annot(_rotated_outline(kind, x0, y0, x1, y1, rot))
    elif kind == "rect":
        a = page.add_rect_annot(pymupdf.Rect(x0, y0, x1, y1))
    elif kind == "ellipse":
        a = page.add_circle_annot(pymupdf.Rect(x0, y0, x1, y1))
    elif kind == "triangle":
        a = page.add_polygon_annot([pymupdf.Point((x0 + x1) / 2, y0), pymupdf.Point(x1, y1), pymupdf.Point(x0, y1)])
    else:
        a = page.add_line_annot(pymupdf.Point(x0, y0), pymupdf.Point(x1, y1))
        a.set_line_ends(pymupdf.PDF_ANNOT_LE_NONE,
                        pymupdf.PDF_ANNOT_LE_CLOSED_ARROW if kind == "arrow" else pymupdf.PDF_ANNOT_LE_NONE)
    colors = {"stroke": hex_to_rgb(stroke)}
    if fill:
        colors["fill"] = hex_to_rgb(fill)
    elif kind == "arrow":
        colors["fill"] = hex_to_rgb(stroke)  # pointe de flèche pleine
    a.set_colors(**colors)
    a.set_border(width=width)
    meta = {"kind": kind, "stroke": stroke, "width": width, "fill": fill, "rect": [x0, y0, x1, y1]}
    if rot and kind in BOX_SHAPES:
        meta["rot"] = rot
    a.set_info(subject=TAG + json.dumps(meta))
    a.update()


def annotate(pdf_bytes, payload):
    """Renvoie (PDF, rapport) avec les modifications du contenu natif et exactement les annotations
    reçues (les anciennes annotations sont remplacées)."""
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    report = {}
    if payload.get("natives") or payload.get("nimages"):
        report = pe.apply_native(doc, payload.get("natives", []), payload.get("nimages", []))
    clear_managed(doc)  # on repart propre : pas de doublons avec ce qui existait déjà
    count = len(doc)
    ctx = {}

    def page_of(item):
        n = int(item.get("page", 0))
        return doc[n - 1] if 1 <= n <= count else None

    for h in payload.get("highlights", []):
        page = page_of(h)
        if page is None or not h.get("rects"):
            continue
        h = transform_item(h, "h", page, True)
        quads = [pymupdf.Rect(*r).quad for r in h["rects"]]
        a = page.add_highlight_annot(quads=quads)
        a.set_colors(stroke=hex_to_rgb(safe_hex(h.get("color"), DEFAULT_HL)))
        a.update()

    for n in payload.get("notes", []):
        page = page_of(n)
        if page is not None:
            n = transform_item(n, "n", page, True)
            page.add_text_annot(pymupdf.Point(n["x"], n["y"]), n.get("text", ""))

    # Textes et formes dans un seul ordre d'empilement (champ « z » : le plus grand est au-dessus ;
    # sans « z », l'ordre reçu est conservé, formes au-dessus des textes comme avant).
    stack = [("t", t) for t in payload.get("textboxes", [])] + [("s", s) for s in payload.get("shapes", [])]

    def zkey(entry):
        try:
            return float(entry[1].get("z"))
        except (TypeError, ValueError):
            return float("inf") if entry[0] == "s" else float("-inf")  # pas de z : ancien comportement
    stack.sort(key=zkey)  # tri stable

    for kind, t in stack:
        if kind == "s":
            page = page_of(t)
            if page is not None:
                add_shape(page, transform_item(t, "s", page, True))
            continue
        page = page_of(t)
        paras = pe.normalize_paras(t)
        if page is None or not pe.plain_text(paras).strip():
            continue  # on n'écrit pas les zones vides
        t = transform_item(t, "t", page, True)
        style = {
            "font": t.get("font") if t.get("font") in FONTS else "helv",
            "size": min(max(float(t.get("size", 14)), 4), 200),
            "color": safe_hex(t.get("color"), "#000000"),
            "align": t.get("align") if t.get("align") in (0, 1, 2) else 0,
            "fill": safe_hex(t.get("fill"), None),
            "border": bool(t.get("border")),
            "lh": min(max(float(t.get("lh", 1.2)), 0.8), 3.0),
            "rot": _rot_of(t),
        }
        rect = pymupdf.Rect(t["x0"], t["y0"], t["x1"], t["y1"])
        svg = t.get("svg") if t.get("math") else None
        if svg and isinstance(svg, str) and len(svg) < 3_000_000 and svg.lstrip().startswith("<svg") and "<script" not in svg.lower() and "<foreignobject" not in svg.lower():
            try:
                a = pe.write_math_annot(doc, page, rect, paras, style, svg, ctx)
                a.set_info(subject=TAG + json.dumps({**style, "rect": list(a.rect), "paras": paras, "math": True}))
                pe.rotate_annot(a, style["rot"], ctx)
                continue
            except Exception as exc:  # dessin illisible : on retombe sur le texte du code (la formule reste rééditable)
                print("formule : dessin ignoré :", exc)
        a = pe.write_text_annot(doc, page, rect, paras, style, ctx)
        a.set_info(subject=TAG + json.dumps({**style, "rect": list(a.rect), "paras": paras, **({"math": True} if t.get("math") else {})}))
        pe.rotate_annot(a, style["rot"], ctx)  # après les métadonnées : elles gardent le rectangle non tourné

    pe.finalize_aps(doc, ctx)  # en dernier : voir la remarque dans pdfedit.write_text_annot
    out = doc.tobytes(garbage=1, deflate=True)
    doc.close()
    return out, report


def annotations_json(pdf_bytes):
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    highlights, notes, textboxes, shapes = read_annotations(doc)
    doc.close()
    return {"highlights": highlights, "notes": notes, "textboxes": textboxes, "shapes": shapes}


# ---------- Routes ----------
@app.get("/")
def home():
    return send_from_directory("static", "index.html")


@app.get("/sw.js")
def service_worker():
    """Mode hors ligne : le script doit être servi à la racine, et toujours revérifié (une mise à jour de PDM met à jour la copie hors ligne)."""
    r = send_from_directory("static", "sw.js", mimetype="application/javascript", max_age=0)
    r.headers["Cache-Control"] = "no-cache"
    return r


@app.get("/offline-manifest.json")
def offline_manifest():
    """Les fichiers de l'application à garder pour travailler sans réseau (jamais de documents ni de données : seulement le code)."""
    files = ["/"] + sorted("/static/" + p.relative_to(ROOT_STATIC).as_posix() for p in ROOT_STATIC.rglob("*")
                           if p.is_file() and p.suffix in (".js", ".css", ".svg", ".html", ".woff2", ".woff", ".ttf", ".json", ".wasm", ".mjs") and p.name != "sw.js" and p.name != "login.html")
    r = jsonify(files=files)
    r.headers["Cache-Control"] = "no-cache"
    return r


@app.get("/login")
def login_page():
    if AUTH_ENABLED and _logged_in():
        return redirect("/")
    dw = deepwell_url()
    if dw and not (request.args.get("local") == "1" and _local_login_allowed()):  # compte unique : on se connecte sur DeepWell, qui renvoie ici
        return redirect(f"{dw}/?pdm_return={quote(request.url_root, safe='')}")
    return send_from_directory("static", "login.html")


def _b64u(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


@app.get("/sso/callback")
def sso_callback():
    """Retour de DeepWell : jeton signé (clé d'intégration), valable une minute, utilisable une seule fois."""
    ip = request.remote_addr or "?"
    bad = (jsonify(error="Connexion refusée"), 401)
    if _too_many_fails(ip):
        return bad
    try:
        body, sig = request.args.get("token", "").split(".")
        good = _b64u(hmac.new(integration_key().encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig.encode(), good.encode()):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        now = time.time()
        if float(data["exp"]) < now or str(data["jti"]) in _SSO_SEEN:
            raise ValueError
        _SSO_SEEN[str(data["jti"])] = now
        for k in [k for k, t in _SSO_SEEN.items() if now - t > 300]:
            _SSO_SEEN.pop(k, None)
        uid = re.sub(r"[^A-Za-z0-9_-]", "", str(data["uid"]))
        if not uid:
            raise ValueError
    except Exception:
        _FAILS.setdefault(ip, []).append(time.time())
        return bad
    session.clear()
    session["dw"] = {"id": uid, "name": str(data.get("name") or "")[:80], "role": "admin" if data.get("role") == "admin" else "user"}
    session["dwt"] = time.time()
    session.permanent = True
    nxt = request.args.get("next", "/")
    return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else "/")


_SSO_SEEN = {}  # identifiants de jetons déjà utilisés


@app.post("/api/login")
def api_login():
    if not AUTH_ENABLED:
        return jsonify(ok=True)
    if not _local_login_allowed():
        return jsonify(error="Connectez-vous avec votre compte DeepWell."), 403
    ip = request.remote_addr or "?"
    if _too_many_fails(ip):
        return jsonify(error="Trop d'essais. Réessayez dans quelques minutes."), 429
    data = request.get_json(silent=True) or {}
    user_ok = hmac.compare_digest(str(data.get("username", "")).encode(), AUTH_USER.encode())
    pass_ok = _password_ok(str(data.get("password", "")))  # toujours calculé : même durée dans tous les cas
    if not (user_ok and pass_ok):
        _FAILS.setdefault(ip, []).append(time.time())
        time.sleep(0.6)
        return jsonify(error="Identifiant ou mot de passe incorrect."), 401
    _FAILS.pop(ip, None)
    session.clear()
    session["u"], session["v"] = AUTH_USER, PW_VERSION
    session.permanent = bool(data.get("remember"))  # « Rester connecté » : cookie durable ; sinon : jusqu'à la fermeture
    return jsonify(ok=True)


# ---------- Réglages rattachés au compte DeepWell (thème, texte par défaut, formules récentes…) ----------
_PREF_KEYS = {"prefs", "pdm.mathRecent", "pdm.mathMine"}


def _prefs_file():
    d = _dw_session()
    uid = d["id"] if d else "local"
    folder = ROOT_DOCS / ".userprefs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / ((re.sub(r"[^A-Za-z0-9_-]", "", str(uid)) or "local") + ".json")


@app.get("/api/userprefs")
def userprefs_get():
    try:
        return jsonify(data=json.loads(_prefs_file().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return jsonify(data=None)


@app.put("/api/userprefs")
def userprefs_put():
    raw = (request.get_json(silent=True) or {}).get("data")
    if not isinstance(raw, dict):
        return jsonify(error="Format invalide"), 400
    clean = {}
    for k, v in raw.items():
        if k in _PREF_KEYS and isinstance(v, str) and len(v) <= 60000:
            try:
                json.loads(v)
            except ValueError:
                continue
            clean[k] = v
    _prefs_file().write_text(json.dumps(clean, ensure_ascii=False), encoding="utf-8")
    return jsonify(ok=True, keys=len(clean))


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/me")
def api_me():
    d = _dw_session()
    return jsonify(auth=AUTH_ENABLED, logged=(not AUTH_ENABLED) or _logged_in(), days=SESSION_DAYS, sso=bool(d), name=(d or {}).get("name", ""))


# ---- Mises à jour depuis la console (« /update all ») : PDM relaie, de serveur à serveur, vers les routes de déploiement de DeepWell.
# Réservé au compte administrateur ; DeepWell vérifie lui-même (clé d'intégration + il doit être le PROPRIÉTAIRE) et fait la sauvegarde avant chaque mise à jour.
def _dw_deploy(path, body=None):
    import urllib.request, urllib.error
    d, base = _dw_session(), deepwell_url()
    if not d or d.get("role") != "admin" or not base:
        return jsonify(error="commande inconnue"), 404
    sep = "&" if "?" in path else "?"
    url = f"{base}/api/integration/deploy{path}{sep}user_id={quote(str(d['id']))}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                 headers={"X-PDM-Key": integration_key(), "X-DW": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            return jsonify(json.loads(r.read() or b"{}"))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error", "")
        except Exception:
            msg = ""
        return jsonify(error=msg or f"DeepWell a refusé (code {e.code})"), (e.code if e.code in (400, 403, 409, 503, 500) else 502)
    except Exception:
        return jsonify(error="DeepWell injoignable"), 502


@app.get("/api/dwdeploy/status")
def dwdeploy_status():
    return _dw_deploy("/status")


@app.get("/api/dwdeploy/jobs/<int:jid>")
def dwdeploy_job(jid):
    return _dw_deploy(f"/jobs/{jid}")


@app.post("/api/dwdeploy/request")
def dwdeploy_request():
    b = request.get_json(silent=True) or {}
    return _dw_deploy("/request", {"app": str(b.get("app") or ""), "action": "auto"})


@app.get("/api/releases")
def api_releases():
    return jsonify(version=VERSION, releases=RELEASES)


@app.get("/healthz")
def healthz():
    """Contrôle de santé pour Docker : le service répond et le dossier des documents est accessible."""
    ok = DOCS.is_dir() and os.access(DOCS, os.W_OK)
    return jsonify(status="ok" if ok else "erreur"), (200 if ok else 503)


_PAGES = {}  # (nom) -> (taille, date de modif, nombre de pages) : évite de rouvrir chaque PDF à chaque affichage de l'accueil


def _page_count(p, st):
    key = (st.st_size, st.st_mtime_ns)
    hit = _PAGES.get(str(p))
    if hit and hit[0] == key:
        return hit[1]
    n = 0
    try:
        d = pymupdf.open(p)
        n = d.page_count
        d.close()
    except Exception:
        return 0  # illisible : on ne mémorise pas (il pourra être réparé)
    _PAGES[str(p)] = (key, n)
    if len(_PAGES) > 5000:
        _PAGES.pop(next(iter(_PAGES)))
    return n


@app.get("/api/docs")
def list_docs():
    """Les PDF de Mes documents, du plus récemment travaillé au plus ancien (page d'accueil)."""
    items = []
    meta = read_dossiers()
    for p in DOCS.glob("*.pdf"):
        st = p.stat()
        modified, draft = st.st_mtime, False
        pf = project_file(p.name)
        if pf.exists():
            draft, modified = True, max(modified, pf.stat().st_mtime)
        pages = _page_count(p, st)
        items.append({"name": p.name, "size": st.st_size, "modified": modified, "draft": draft, "pages": pages,
                      "folder": norm_path((meta.get(p.name) or {}).get("dossier", ""))})
    for p in DOCS.glob("*.pdmdoc"):  # documents texte (façon Word)
        st = p.stat()
        items.append({"name": p.name, "size": st.st_size, "modified": st.st_mtime, "draft": False, "pages": 0, "kind": "text",
                      "folder": norm_path((meta.get(p.name) or {}).get("dossier", ""))})
    items.sort(key=lambda i: i["modified"], reverse=True)
    if CACHE.exists():  # ménage : miniatures de documents qui n'existent plus (recalculables, donc sans risque)
        known = {i["name"].rsplit(".", 1)[0] for i in items}
        for t in CACHE.glob("*.png"):
            if t.stem not in known and not t.name.endswith(".tmp.png"):
                try:
                    t.unlink()
                except OSError:
                    pass
    return jsonify(items[:1000])


def _folder_item(path, docs_by_folder, folders):
    sub = [f for f in folders if "/" in f and f.rsplit("/", 1)[0] == path]
    return {"path": path, "name": path.rsplit("/", 1)[-1], "parent": path.rsplit("/", 1)[0] if "/" in path else "",
            "items": len(sub) + docs_by_folder.get(path, 0)}


@app.get("/api/folders")
def list_folders():
    """Tous les dossiers (avec le nombre d'éléments directs) : l'accueil affiche ceux du dossier courant."""
    folders = sorted(all_folders(), key=lambda x: x.lower())
    count = {}
    for info in read_dossiers().values():
        d = norm_path(info.get("dossier", ""))
        count[d] = count.get(d, 0) + 1
    return jsonify([_folder_item(f, count, folders) for f in folders])


def _folder_args():
    b = request.get_json(silent=True) or {}
    return b, norm_path(b.get("path"))


@app.post("/api/folders")
def folder_create():
    """Crée un dossier : « parent » (facultatif) + « name »."""
    b = request.get_json(silent=True) or {}
    name = norm_path(b.get("name"))
    if not name or "/" in name:
        return jsonify(error="Donnez un nom au dossier (sans « / »)."), 400
    path = norm_path(f"{norm_path(b.get('parent'))}/{name}")
    if path in all_folders():
        return jsonify(error=f"Le dossier « {name} » existe déjà ici."), 409
    write_arbo(read_arbo() + [path])
    return jsonify(ok=True, path=path)


@app.post("/api/folders/rename")
def folder_rename():
    b, path = _folder_args()
    name = norm_path(b.get("newName"))
    if path not in all_folders() or not name or "/" in name:
        return jsonify(error="Dossier introuvable ou nom invalide."), 400
    new = norm_path(f"{path.rsplit('/', 1)[0] if '/' in path else ''}/{name}")
    if new == path:
        return jsonify(ok=True, path=path)
    if new in all_folders():
        return jsonify(error=f"Le dossier « {name} » existe déjà ici."), 409
    rewrite_paths(lambda f: new + f[len(path):] if f == path or f.startswith(path + "/") else f)
    return jsonify(ok=True, path=new)


@app.post("/api/folders/move")
def folder_move():
    """Déplace un dossier (avec tout son contenu) dans « to » ('' = l'accueil)."""
    b, path = _folder_args()
    to = norm_path(b.get("to"))
    if path not in all_folders() or (to and to not in all_folders()):
        return jsonify(error="Dossier introuvable."), 404
    if to == path or to.startswith(path + "/"):
        return jsonify(error="Un dossier ne peut pas être déplacé dans lui-même."), 400
    new = norm_path(f"{to}/{path.rsplit('/', 1)[-1]}")
    if new == path:
        return jsonify(ok=True, path=path)
    if new in all_folders():
        return jsonify(error="Un dossier du même nom existe déjà à cet endroit."), 409
    rewrite_paths(lambda f: new + f[len(path):] if f == path or f.startswith(path + "/") else f)
    return jsonify(ok=True, path=new)


@app.post("/api/folders/delete")
def folder_delete():
    """Supprime le dossier SEUL : ses documents et sous-dossiers remontent dans le dossier parent (rien n'est perdu)."""
    b, path = _folder_args()
    if path not in all_folders():
        return jsonify(error="Dossier introuvable."), 404
    parent = path.rsplit("/", 1)[0] if "/" in path else ""
    def fn(f):
        if f == path:
            return parent or None
        return norm_path(f"{parent}/{f[len(path) + 1:]}") if f.startswith(path + "/") else f
    rewrite_paths(fn)
    return jsonify(ok=True)


@app.post("/api/docs/<name>/move")
def doc_move(name):
    p = text_file(name) if name.lower().endswith(".pdmdoc") else doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    to = norm_path((request.get_json(silent=True) or {}).get("folder"))
    m = read_dossiers()
    remember(m.get(p.name, {}).get("dossier", ""))
    m.setdefault(p.name, {})["dossier"] = to
    write_dossiers(m)
    remember(to)
    return jsonify(ok=True, folder=to)


@app.post("/api/docs")
def add_doc():
    """Ajoute à Mes documents le PDF choisi, et renvoie ses annotations déjà présentes."""
    f = request.files.get("file")
    if f is None:
        return jsonify(error="Aucun fichier reçu"), 400
    data = f.read()
    try:
        info = annotations_json(data)
    except Exception:
        return jsonify(error="Ce fichier n'est pas un PDF valide"), 400
    name = unique_name(f.filename or "document.pdf")
    (DOCS / name).write_bytes(data)
    where = norm_path(request.form.get("folder"))  # le document arrive dans le dossier ouvert à l'écran
    if where:
        m = read_dossiers()
        m[name] = {**m.get(name, {}), "dossier": where}
        write_dossiers(m)
        remember(where)
    return jsonify(name=name, **info)


PAPER_SIZES = {"a3", "a4", "a5", "a6", "letter", "legal"}


@app.post("/api/docs/new")
def new_blank_doc():
    """Crée un PDF vierge : format, orientation, nombre de pages et fond (blanc, lignes ou carreaux au choix)."""
    b = request.get_json(silent=True) or {}
    fmt = str(b.get("format") or "a4").lower()
    if fmt not in PAPER_SIZES:
        return jsonify(error="Format inconnu"), 400
    bg = b.get("bg") if b.get("bg") in SHEET_BGS else "blank"
    try:
        count = int(b.get("pages", 1))
    except (TypeError, ValueError):
        return jsonify(error="Nombre de pages invalide"), 400
    if not 1 <= count <= 200:
        return jsonify(error="Entre 1 et 200 pages"), 400
    w, h = pymupdf.paper_size(fmt)
    if b.get("landscape"):
        w, h = h, w
    doc = pymupdf.open()
    for _ in range(count):
        page = doc.new_page(width=w, height=h)
        _draw_sheet_bg(page, bg)
    title = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", " ", str(b.get("name") or "").strip())[:80].strip() or "Document vierge"
    if title.lower().endswith(".pdf"):
        title = title[:-4].strip() or "Document vierge"
    name = unique_name(title + ".pdf")
    doc.set_metadata({"title": title})
    (DOCS / name).write_bytes(doc.tobytes(garbage=1, deflate=True))
    doc.close()
    where = norm_path(b.get("folder"))
    if where:
        m = read_dossiers()
        m[name] = {**m.get(name, {}), "dossier": where}
        write_dossiers(m)
        remember(where)
    return jsonify(name=name, pages=count)


@app.get("/api/docs/<name>/annotations")
def doc_annotations(name):
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    return jsonify(name=p.name, **annotations_json(p.read_bytes()))


@app.get("/api/docs/<name>/pdf")
def doc_pdf(name):
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    if request.args.get("dl") == "1":  # « Télécharger l'original » : le PDF d'origine n'est jamais modifié par l'éditeur
        return send_file(p, mimetype="application/pdf", max_age=0, as_attachment=True, download_name=p.name)
    return send_file(p, mimetype="application/pdf", max_age=0)


@app.get("/api/docs/<name>/project")
def project_get(name):
    """Le brouillon enregistré automatiquement (ou null si le document n'a jamais été modifié)."""
    if not doc_file(name).exists():
        return jsonify(error="Document introuvable"), 404
    return jsonify(project=read_project(name))


@app.put("/api/docs/<name>/project")
def project_put(name):
    """Enregistre le brouillon. « baseRev » = la version que le navigateur croit être la dernière : si le
    brouillon a changé entre-temps (autre onglet), on refuse pour ne pas écraser un travail plus récent."""
    if not doc_file(name).exists():
        return jsonify(error="Document introuvable"), 404
    if (request.content_length or 0) > 20 * 1024 * 1024:
        return jsonify(error="Brouillon trop volumineux"), 413
    data = request.get_json(silent=True) or {}
    state = data.get("state")
    if not isinstance(state, dict):
        return jsonify(error="Brouillon invalide"), 400
    cur = read_project(name)
    cur_rev = int(cur.get("rev", 0)) if cur else 0
    try:
        base = int(data.get("baseRev", -1))
    except (TypeError, ValueError):
        base = -1
    if base != cur_rev and not data.get("force"):
        return jsonify(error="Ce document a été modifié ailleurs (un autre onglet ?).", rev=cur_rev), 409
    proj = {"rev": cur_rev + 1, "saved": time.time(), "state": state}
    write_json_atomic(project_file(name), proj)
    return jsonify(rev=proj["rev"], saved=proj["saved"])


_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _num(v, lo, hi, default):
    return min(max(float(v), lo), hi) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _clean_tools(t):
    """Réglages d'outils par document (texte, formes, dessin) : on ne garde que des valeurs valides."""
    if not isinstance(t, dict):
        return None
    col = lambda v, d=None: v if isinstance(v, str) and _HEX.match(v) else d
    out = {}
    x = t.get("text")
    if isinstance(x, dict):
        font = x.get("font")
        out["text"] = {"font": font if isinstance(font, str) and re.match(r"^[a-z]{3,6}$", font) else "helv", "size": _num(x.get("size"), 1, 400, 14), "color": col(x.get("color"), "#000000"),
                       "align": int(_num(x.get("align"), 0, 3, 0)), "fill": col(x.get("fill")), "border": bool(x.get("border")), "lh": _num(x.get("lh"), 0.5, 4, 1.2)}
    x = t.get("shape")
    if isinstance(x, dict):
        out["shape"] = {"kind": x.get("kind") if x.get("kind") in ("rect", "ellipse", "triangle", "line", "arrow", "pen") else "rect", "stroke": col(x.get("stroke"), "#e03131"),
                        "width": _num(x.get("width"), 1, 30, 2), "fill": col(x.get("fill"))}
    x = t.get("draw")
    if isinstance(x, dict):
        out["draw"] = {"stroke": col(x.get("stroke"), "#e03131"), "width": _num(x.get("width"), 1, 30, 3)}
    return out or None


@app.get("/api/docs/<name>/meta")
def meta_get(name):
    """Réglages du document, indépendants du brouillon : pages épinglées et numéro de la première page."""
    if not doc_file(name).exists():
        return jsonify(error="Document introuvable"), 404
    try:
        m = json.loads(meta_file(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        m = {}
    return jsonify(pins=[int(x) for x in m.get("pins", []) if isinstance(x, int)][:500], firstPage=int(m.get("firstPage", 1)) if isinstance(m.get("firstPage", 1), int) else 1, tools=_clean_tools(m.get("tools")), sheets=_sheets_of(m))


@app.get("/api/docs/<name>/toc")
def toc_get(name):
    """Sommaire (signets) du PDF : [{level, title, page}], vide si le PDF n'en a pas."""
    f = doc_file(name)
    if not f.exists():
        return jsonify(error="Document introuvable"), 404
    try:
        with pymupdf.open(str(f)) as d:
            n = d.page_count
            toc = [{"level": int(l), "title": str(t).strip()[:200], "page": int(p)} for l, t, p in d.get_toc(simple=True) if isinstance(p, int) and 1 <= p <= n and str(t).strip()]
    except Exception:
        toc = []
    return jsonify(toc=toc[:2000])


@app.put("/api/docs/<name>/meta")
def meta_put(name):
    if not doc_file(name).exists():
        return jsonify(error="Document introuvable"), 404
    d = request.get_json(silent=True) or {}
    pins = sorted({int(x) for x in (d.get("pins") or []) if isinstance(x, int) and 1 <= x <= 100000})[:500]
    fp = d.get("firstPage", 1)
    fp = fp if isinstance(fp, int) and -9999 <= fp <= 99999 else 1
    meta_file(name).parent.mkdir(parents=True, exist_ok=True)
    tools = _clean_tools(d.get("tools"))
    write_json_atomic(meta_file(name), {"pins": pins, "firstPage": fp, "tools": tools, "sheets": _sheets_of(_read_meta(name))})  # les feuilles ne se modifient que par les opérations de pages
    return jsonify(ok=True, pins=pins, firstPage=fp, tools=tools)


@app.delete("/api/docs/<name>/project")
def project_delete(name):
    """Revient au PDF d'origine : le brouillon est supprimé."""
    for f in (project_file(name), thumb_file(name)):
        try:
            f.unlink(missing_ok=True)
        except OSError:
            pass
    return jsonify(ok=True)


@app.post("/api/docs/<name>/rename")
def doc_rename(name):
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    want = str((request.get_json(silent=True) or {}).get("newName") or "").strip()
    if not want:
        return jsonify(error="Donnez un nom au document."), 400
    new = doc_file(want)
    if new == p:
        return jsonify(ok=True, name=p.name)
    if new.exists():
        return jsonify(error=f"Un document « {new.name} » existe déjà"), 409
    p.rename(new)
    m = read_dossiers()
    if p.name in m:
        m[new.name] = m.pop(p.name)
        write_dossiers(m)
    for fsrc, fdst in ((project_file(p.name), project_file(new.name)), (meta_file(p.name), meta_file(new.name))):
        if fsrc.exists():  # le brouillon et les réglages du document le suivent
            fdst.parent.mkdir(parents=True, exist_ok=True)
            fsrc.replace(fdst)
    try:  # la miniature se recalcule toute seule : inutile de la déplacer (et Windows refuse si elle est en cours de lecture)
        thumb_file(p.name).unlink(missing_ok=True)
    except OSError:
        pass
    return jsonify(ok=True, name=new.name)


@app.get("/api/docs/<name>/thumb")
def doc_thumb(name):
    """Miniature de la 1re page, AVEC vos modifications (recalculée seulement si le document a changé)."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    t, pf = thumb_file(name), project_file(name)
    newest = max(p.stat().st_mtime, pf.stat().st_mtime if pf.exists() else 0)
    if not t.exists() or t.stat().st_mtime < newest:
        try:
            data = p.read_bytes()
            proj = read_project(name)
            if proj and isinstance(proj.get("state"), dict):
                data, _ = annotate(data, proj["state"])
            doc = pymupdf.open(stream=data, filetype="pdf")
            page = doc[0]
            zoom = 360 / max(page.rect.width, 1)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            CACHE.mkdir(parents=True, exist_ok=True)
            tmp = t.with_name(t.name + ".tmp.png")
            pix.save(tmp)
            tmp.replace(t)
            doc.close()
        except Exception:
            return jsonify(error="Miniature indisponible"), 404
    return send_file(t, mimetype="image/png", max_age=0)


@app.get("/api/docs/<name>/export")
def doc_export(name):
    """Télécharge le PDF final depuis la page d'accueil, sans l'ouvrir : l'original + votre brouillon."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    proj = read_project(name)
    if proj and isinstance(proj.get("state"), dict):
        out, _ = annotate(p.read_bytes(), proj["state"])
        return send_file(io.BytesIO(out), mimetype="application/pdf", as_attachment=True, download_name=p.name)
    return send_file(p, mimetype="application/pdf", as_attachment=True, download_name=p.name)



# ---------- Opérations sur les pages (menu clic droit du panneau des pages) ----------
def _page_op_state(state, op, wanted, mapping, deg, sizes):
    """Met le brouillon d'accord avec la nouvelle numérotation des pages (et fait tourner ce qui est dessiné sur les pages tournées)."""
    out = dict(state)
    for key in ("highlights", "notes", "textboxes", "shapes", "natives", "nimages"):
        items, new = state.get(key) or [], []
        for it in items:
            if not isinstance(it, dict):
                continue
            n = int(it.get("page", 0) or 0)
            if op == "delete":
                if n in wanted:
                    continue
                new.append({**it, "page": mapping[n]})
            elif op in ("reorder", "blank"):
                new.append({**it, "page": mapping.get(n, n)})
            elif op == "duplicate":
                new.append({**it, "page": mapping[n]})
                if n in wanted:
                    new.append(copy.deepcopy({**it, "page": mapping[n] + 1}))
            else:  # rotate
                new.append(_rotate_draft_item(it, key, deg, sizes[n]) if n in wanted else it)
        out[key] = new
    if isinstance(out.get("lastPage"), int) and op != "rotate":
        out["lastPage"] = mapping.get(out["lastPage"], 1)
    return out


def _rotate_draft_item(it, key, deg, size):
    """Un élément du brouillon après rotation de sa page (repère de l'écran : x vers la droite, y vers le bas)."""
    W, H = size
    P = {90: lambda x, y: (H - y, x), 180: lambda x, y: (W - x, H - y), 270: lambda x, y: (y, W - x)}[deg]
    it = dict(it)
    if key == "highlights":
        rects = []
        for a in it.get("rects") or []:
            p0, p1 = P(a[0], a[1]), P(a[2], a[3])
            rects.append([min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])])
        it["rects"] = rects
    elif key == "notes":
        it["x"], it["y"] = P(float(it["x"]), float(it["y"]))
    elif key in ("natives", "nimages"):
        pass  # refusés avant (voir page_ops)
    elif "paras" in it or it.get("kind") in BOX_SHAPES:
        x0, y0, x1, y1 = (float(it[k]) for k in ("x0", "y0", "x1", "y1"))
        cx, cy = P((x0 + x1) / 2, (y0 + y1) / 2)
        w, h = abs(x1 - x0), abs(y1 - y0)
        it.update(x0=cx - w / 2, x1=cx + w / 2, y0=cy - h / 2, y1=cy + h / 2, rot=_rot_of({"rot": float(it.get("rot") or 0) + deg}))
    else:
        it["x0"], it["y0"] = P(float(it["x0"]), float(it["y0"]))
        it["x1"], it["y1"] = P(float(it["x1"]), float(it["y1"]))
        if it.get("pts"):
            it["pts"] = [list(P(float(q[0]), float(q[1]))) for q in it["pts"]]
    return it


SHEET_BGS = ("blank", "lines", "grid")


def _read_meta(name):
    try:
        m = json.loads(meta_file(name).read_text(encoding="utf-8"))
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def _sheets_of(m):
    """Feuilles de développement d'un document : [{n: page de la feuille, parent: page du cours, bg: fond}] (géré par le serveur)."""
    out = []
    for s in (m or {}).get("sheets") or []:
        if isinstance(s, dict) and isinstance(s.get("n"), int) and isinstance(s.get("parent"), int) and s.get("bg") in SHEET_BGS:
            out.append({"n": s["n"], "parent": s["parent"], "bg": s["bg"]})
    return out[:2000]


def _draw_sheet_bg(page, bg):
    """Dessine le fond d'une feuille dans le PDF lui-même (lignes ou carreaux discrets) : il sort donc aussi à l'impression."""
    if bg not in ("lines", "grid"):
        return
    r, sh, col = page.rect, page.new_shape(), (0.76, 0.80, 0.88)
    if bg == "grid":
        step = 14.17  # 5 mm
        x = r.x0 + step
        while x < r.x1 - 4:
            sh.draw_line((x, r.y0), (x, r.y1)); x += step
        y = r.y0 + step
        while y < r.y1 - 4:
            sh.draw_line((r.x0, y), (r.x1, y)); y += step
        sh.finish(color=col, width=0.35)
    else:
        y = r.y0 + 64
        while y < r.y1 - 28:
            sh.draw_line((r.x0 + 34, y), (r.x1 - 34, y)); y += 24
        sh.finish(color=col, width=0.6)
    sh.commit()


@app.post("/api/docs/<name>/pages")
def page_ops(name):
    """Tourner, dupliquer ou supprimer des pages du document. Le PDF d'origine est d'abord copié dans les brouillons (annulable à la main),
    puis le brouillon (zones, formes, surlignages, épingles) est renuméroté pour rester collé aux bonnes pages."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    d = request.get_json(silent=True) or {}
    op = d.get("action")
    if op not in ("rotate", "duplicate", "delete", "reorder", "blank", "sheet_bg"):
        return jsonify(error="Action inconnue"), 400
    deg = int(d.get("deg") or 90) % 360
    if op == "rotate" and deg not in (90, 180, 270):
        return jsonify(error="Angle invalide"), 400
    doc = pymupdf.open(stream=p.read_bytes(), filetype="pdf")
    total = doc.page_count
    wanted = sorted({int(n) for n in (d.get("pages") or []) if isinstance(n, (int, float)) and 1 <= int(n) <= total})
    order, after, count = [], 0, 1
    if op == "reorder":  # nouvel ordre : order[i] = ancien numéro de la page qui devient la page i+1
        try:
            order = [int(n) for n in (d.get("order") or [])]
        except (TypeError, ValueError):
            order = []
        if sorted(order) != list(range(1, total + 1)):
            doc.close(); return jsonify(error="Ordre invalide"), 400
        if order == list(range(1, total + 1)):
            doc.close(); return jsonify(ok=True, pages=total)
    sheet_parent, sheet_bg = None, None
    if op == "blank":  # pages blanches insérées après la page « after » (0 = au tout début)
        try:
            after, count = int(d.get("after", 0)), int(d.get("count") or 1)
            if d.get("parent") is not None:
                sheet_parent = int(d.get("parent"))
        except (TypeError, ValueError):
            doc.close(); return jsonify(error="Position invalide"), 400
        if not (0 <= after <= total) or not (1 <= count <= 50):
            doc.close(); return jsonify(error="Position invalide"), 400
        if sheet_parent is not None:  # feuille de développement : liée à une page du cours, avec son fond
            sheet_bg = d.get("bg") if d.get("bg") in SHEET_BGS else "blank"
            count = 1
            if not (1 <= sheet_parent <= total):
                doc.close(); return jsonify(error="Page du cours inconnue"), 400
    elif op == "sheet_bg":  # changer le fond d'une feuille existante
        sheet_bg = d.get("bg")
        if sheet_bg not in SHEET_BGS or not any(x["n"] in wanted for x in _sheets_of(_read_meta(name))):
            doc.close(); return jsonify(error="Ce n'est pas une feuille"), 400
    if op in ("rotate", "duplicate", "delete", "sheet_bg") and not wanted:
        doc.close(); return jsonify(error="Aucune page valide"), 400
    if op == "delete" and len(wanted) >= total:
        doc.close(); return jsonify(error="Impossible de supprimer toutes les pages"), 400
    proj = read_project(name)
    state = (proj or {}).get("state") or {}
    if op == "rotate":
        for key in ("natives", "nimages"):
            if any(isinstance(i, dict) and int(i.get("page", 0) or 0) in wanted for i in state.get(key) or []):
                doc.close(); return jsonify(error="Le contenu du PDF a été modifié sur cette page : annulez ces modifications avant de la tourner."), 409
    sizes = {n: (doc[n - 1].rect.width, doc[n - 1].rect.height) for n in wanted}
    bak = project_file(name).parent / f"{Path(name).stem}.avant-pages-{int(time.time())}.pdf"
    bak.parent.mkdir(parents=True, exist_ok=True)
    bak.write_bytes(p.read_bytes())
    mapping = {}
    if op == "rotate":
        for n in wanted:
            pg = doc[n - 1]; pg.set_rotation((pg.rotation + deg) % 360)
        mapping = {i: i for i in range(1, total + 1)}
    elif op == "delete":
        doc.delete_pages([n - 1 for n in wanted])
        k = 0
        for i in range(1, total + 1):
            if i in wanted:
                continue
            k += 1; mapping[i] = k
    elif op == "reorder":
        doc.select([n - 1 for n in order])
        mapping = {old: new + 1 for new, old in enumerate(order)}
    elif op == "blank":
        ref = doc[max(sheet_parent or after, 1) - 1].rect  # même format que la page voisine (ou que la page du cours), vu à l'écran
        for _ in range(count):
            npg = doc.new_page(pno=after, width=ref.width, height=ref.height)
            if sheet_bg:
                _draw_sheet_bg(npg, sheet_bg)
        mapping = {i: (i if i <= after else i + count) for i in range(1, total + 1)}
    elif op == "sheet_bg":  # on repart d'une page vierge de même format et même rotation, avec le nouveau fond
        for n in wanted:
            old = doc[n - 1]; rect, rot = old.rect, old.rotation
            doc.delete_page(n - 1)
            npg = doc.new_page(pno=n - 1, width=rect.width, height=rect.height)
            if rot:
                npg.set_rotation(rot)
            _draw_sheet_bg(npg, sheet_bg)
        mapping = {i: i for i in range(1, total + 1)}
    else:  # duplicate : chaque page choisie est suivie de sa copie
        for n in reversed(wanted):
            doc.fullcopy_page(n - 1, n)
        k = 0
        for i in range(1, total + 1):
            k += 1; mapping[i] = k
            if i in wanted:
                k += 1
    new_total = doc.page_count
    data = doc.tobytes(garbage=1, deflate=True)
    doc.close()
    tmp = p.with_name(p.name + ".tmp"); tmp.write_bytes(data); tmp.replace(p)
    if proj:
        proj["state"] = _page_op_state(state, op, set(wanted), mapping, deg, sizes)
        proj["rev"] = int(proj.get("rev", 0)) + 1
        write_json_atomic(project_file(name), proj)
    m = _read_meta(name)
    if op != "rotate":
        pins = []
        for x in m.get("pins", []):
            if isinstance(x, int) and x in mapping and not (op == "delete" and x in wanted):
                pins.append(mapping[x])
        m["pins"] = sorted(set(pins))
    sheets = []
    for sh in _sheets_of(m):  # les feuilles suivent leurs pages
        n, par = sh["n"], sh["parent"]
        if op == "delete" and (n in wanted or par in wanted):
            continue  # page supprimée (ou cours supprimé : la feuille redevient une page ordinaire)
        if n not in mapping or par not in mapping:
            continue
        entry = {"n": mapping[n], "parent": mapping[par], "bg": sh["bg"]}
        if op == "sheet_bg" and n in wanted:
            entry["bg"] = sheet_bg
        sheets.append(entry)
        if op == "duplicate" and n in wanted:
            sheets.append({**entry, "n": mapping[n] + 1})
    if op == "blank" and sheet_parent is not None:
        sheets.append({"n": after + 1, "parent": mapping[sheet_parent], "bg": sheet_bg})
    if sheets or m.get("sheets") or m:
        m["sheets"] = sorted(sheets, key=lambda e: e["n"])
        meta_file(name).parent.mkdir(parents=True, exist_ok=True)
        write_json_atomic(meta_file(name), m)
    return jsonify(ok=True, pages=new_total)

@app.post("/api/docs/<name>/download")
def doc_download(name):
    """Renvoie une copie annotée à télécharger (Mes documents n'est pas modifié)."""
    payload = request.get_json(force=True)
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    out, _ = annotate(p.read_bytes(), payload)
    wanted = payload.get("pages")
    reverse = payload.get("reverse") is True  # « Inverser » : les pages sortent de la dernière à la première
    if reverse and not (isinstance(wanted, list) and wanted):
        wanted = None
    if (isinstance(wanted, list) and wanted) or reverse:  # téléchargement partiel (pages choisies, dans l'ordre du document) et/ou inversé
        d = pymupdf.open(stream=out, filetype="pdf")
        if isinstance(wanted, list) and wanted:
            keep = sorted({int(n) - 1 for n in wanted if isinstance(n, (int, float)) and 1 <= int(n) <= d.page_count})
        else:
            keep = list(range(d.page_count))
        if not keep:
            d.close()
            return jsonify(error="Aucune page valide"), 400
        if reverse:
            keep.reverse()
        d.select(keep)
        out = d.tobytes(garbage=3, deflate=True)
        d.close()
    return send_file(io.BytesIO(out), mimetype="application/pdf", as_attachment=True,
                     download_name=clean_name(payload.get("newName") or p.name))


_QUICK_CACHE = {}


@app.post("/api/docs/<name>/quick-locate")
def quick_locate(name):
    """Saisie rapide (journal de classe) : pour chaque {date, key}, la page et le cadre où écrire."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    data = request.get_json(silent=True) or {}
    items = data.get("items")
    parsed = None
    if isinstance(data.get("line"), str):  # la ligne tapée est comprise ici (une seule syntaxe, côté serveur)
        if re.match(r"^\s*/\s*rempli", data["line"], re.I):
            return jsonify(error="/rempli ouvre un tableau : fais-le depuis la barre de saisie rapide."), 400
        its, err = quick.parse_line(data["line"], _today(data.get("today")))
        if err:
            return jsonify(error=err), 400
        parsed = [{"date": i["date"].isoformat(), "key": i["key"], "text": i["text"], "cmd": i.get("cmd"), "fallback": i["fallback"]} for i in its][:40]
        items = parsed
    if not isinstance(items, list) or not items or len(items) > 40:
        return jsonify(error="Demande invalide"), 400
    idx = _journal_index(p)
    out = []
    for it in items:
        try:
            date = datetime.date.fromisoformat(str(it.get("date", "")))
        except ValueError:
            out.append({"ok": False, "error": "Date invalide"})
            continue
        key = it.get("key")
        key = int(key) if isinstance(key, int) and not isinstance(key, bool) else str(key or "")[:12]
        out.append(quick.locate(idx, date, key, bool(it.get("fallback"))))
    return jsonify(results=out, days=len(idx), items=parsed)


_PROJ_LOCK = threading.Lock()


def _journal_index(path):
    sig = (str(path), path.stat().st_mtime_ns)
    idx = _QUICK_CACHE.get(sig)
    if idx is None:
        idx = quick.LazyIndex(path)
        _QUICK_CACHE.clear()
        _QUICK_CACHE[sig] = idx
    return idx


def journal_doc():
    """Le journal de classe de cette personne : celui choisi (dernier utilisé avec la saisie rapide), sinon un PDF dont le nom contient « JDC » ou « journal »."""
    f = PROJECTS / ".journal.json"
    try:
        name = json.loads(f.read_text(encoding="utf-8")).get("doc")
        if name and doc_file(name).exists():
            return name
    except (OSError, ValueError):
        pass
    cands = sorted((x for x in DOCS.glob("*.pdf") if re.search(r"jdc|journal", x.name, re.I)), key=lambda x: x.stat().st_mtime, reverse=True)
    return cands[0].name if cands else None


def journal_info(set_doc=None):
    """Le journal actuel + la liste des PDF parmi lesquels choisir (les « JDC » / « journal » d'abord)."""
    if set_doc:
        if not doc_file(set_doc).exists():
            return None
        PROJECTS.mkdir(parents=True, exist_ok=True)
        write_json_atomic(PROJECTS / ".journal.json", {"doc": clean_name(set_doc)})
    files = sorted((x for x in DOCS.glob("*.pdf")), key=lambda x: (not re.search(r"jdc|journal", x.name, re.I), -x.stat().st_mtime))
    return {"doc": journal_doc(), "docs": [x.name for x in files][:80]}


@app.get("/api/journal")
def journal_get():
    return jsonify(journal_info())


@app.put("/api/journal")
def journal_put():
    info = journal_info(str((request.get_json(silent=True) or {}).get("doc") or ""))
    return (jsonify(info), 200) if info else (jsonify(error="Document introuvable"), 404)


@app.post("/api/integration/journal")
def integration_journal():
    d = request.get_json(silent=True) or {}
    if d.get("user_id"):
        g.docs_dir = space_for(d.get("user_id"), d.get("user_role"))
    info = journal_info(str(d.get("doc") or "") or None)
    return (jsonify(info), 200) if info else (jsonify(error="Document introuvable"), 404)


def run_quick(line, today_s, doc=None, repeat=None, rows=None):
    """Saisie rapide sans ouvrir le document : écrit directement dans son brouillon.
    `repeat` : [{date, key, text, done}] = recopier le texte sur la période suivante des cours de plusieurs heures."""
    try:
        today = datetime.date.fromisoformat(str(today_s))
    except ValueError:
        today = datetime.date.today()
    if abs((today - datetime.date.today()).days) > 2:
        today = datetime.date.today()
    name = doc or journal_doc()
    if not name or not doc_file(name).exists():
        return {"error": "Aucun journal de classe trouvé dans PDM : ouvre-le une fois et utilise la saisie rapide (Alt+J), ou donne-lui un nom contenant « JDC » ou « journal »."}, 404
    if repeat is not None:
        items = []
        for r in repeat[:40]:
            try:
                items.append({"date": datetime.date.fromisoformat(str(r.get("date"))), "key": r.get("key"), "text": str(r.get("text", ""))[:500], "fallback": False, "row": None, "only_free": True})
            except (ValueError, TypeError):
                continue
        err = None
    elif rows is not None:  # tableau « /rempli » : [{date, key, text, row}]
        items, err = [], None
        for r in rows[:120]:
            try:
                rw = r.get("row")
                items.append({"date": datetime.date.fromisoformat(str(r.get("date"))), "key": r.get("key"), "text": str(r.get("text", ""))[:500], "fallback": False, "row": int(rw) if isinstance(rw, int) and not isinstance(rw, bool) else None})
            except (ValueError, TypeError):
                continue
    else:
        if re.match(r"^\s*/\s*rempli", str(line), re.I):
            return {"error": "/rempli ouvre un tableau : fais-le depuis la barre de saisie rapide."}, 400
        items, err = quick.parse_line(line, today)
        for it in items:
            it.setdefault("row", None)
    if err:
        return {"error": err}, 400
    idx = _journal_index(doc_file(name))
    ok, bad, placed = [], [], []
    with _PROJ_LOCK:
        cur = read_project(name)
        state = cur["state"] if cur and isinstance(cur.get("state"), dict) else {"highlights": [], "lastPage": 1, "natives": [], "nimages": [], "notes": [], "shapes": [], "textboxes": []}
        for it in items:
            key = it["key"] if isinstance(it["key"], int) else str(it["key"])[:12]
            res = quick.locate(idx, it["date"], key, it["fallback"])
            if not res["ok"]:
                bad.append(res["error"] + (" — codes ce jour : " + ", ".join(res["codes"]) if res.get("codes") else ""))
                continue
            if it.get("cmd") == "strike":
                on = quick.strike_state(state, res)
                ok.append("%s/%s %s %s" % (res["date"][8:10], res["date"][5:7], str(it["key"]).upper(), "annulé" if on else "rétabli"))
                placed.append({"date": res["date"], "key": key, "text": "", "rows": 1, "done": 1, "cmd": "strike", "on": on})
                continue
            if not it["text"].strip():
                continue
            used = quick.add_to_state(state, res, it["text"], it.get("row"), it.get("only_free", False))
            if used is None:
                continue  # cours d'une heure (ou déjà recopié partout) : rien à répéter
            ok.append("%s/%s %s" % (res["date"][8:10], res["date"][5:7], str(it["key"]).upper()))
            placed.append({"date": res["date"], "key": key, "text": it["text"], "rows": len(res["row_rects"]), "done": used + 1})
        if ok:
            write_json_atomic(project_file(name), {"rev": (int(cur.get("rev", 0)) if cur else 0) + 1, "saved": time.time(), "state": state})
    return {"ok": ok, "errors": bad, "doc": name, "placed": placed}, 200


def _today(today_s):
    try:
        t = datetime.date.fromisoformat(str(today_s))
    except ValueError:
        return datetime.date.today()
    return t if abs((t - datetime.date.today()).days) <= 2 else datetime.date.today()


def day_info(name, d):
    """Cours de chaque jour demandé (tableau /rempli). « tout ven » = tous les jours encore vides jusqu'à vendredi."""
    today = _today(d.get("today"))
    dl = str(d.get("days_line", ""))
    idx = _journal_index(doc_file(name))
    note = None
    mt = re.match(r"^\s*tou(?:t|tes?)\b\s*(.*)$", dl, re.I)
    if mt:
        ds, err = quick.parse_days(mt.group(1), today)
        if err:
            return None, None, err
        if isinstance(d.get("marks"), list):  # document ouvert : ce que la personne voit (même non enregistré)
            marks = [(int(m.get("page", 0)), float(m.get("y", 0))) for m in d["marks"][:3000] if isinstance(m, dict)]
        else:
            cur = read_project(name)
            st = cur["state"] if cur and isinstance(cur.get("state"), dict) else {}
            marks = [(t.get("page"), t.get("y0", 0)) for t in (st.get("textboxes") or []) if not t.get("native")] + [(t.get("page"), t.get("y0", 0)) for t in (st.get("shapes") or [])]
        dates, skipped, more = quick.empty_days_until(idx, max(ds), marks)
        note = ("%d jour%s déjà rempli%s ignoré%s" % (skipped, "s" if skipped > 1 else "", "s" if skipped > 1 else "", "s" if skipped > 1 else "")) if skipped else ""
        if more:
            note = (note + " · " if note else "") + "seuls les 20 plus récents sont listés (refais la commande ensuite pour la suite)"
        if not dates:
            return [], "Tous les jours jusqu'au %s sont déjà remplis" % max(ds).strftime("%d/%m") + (" (%s)" % note if note else ""), None
    else:
        ds, err = quick.parse_days(dl, today)
        if err:
            return None, None, err
        dates = ds[:10]
    out = []
    for dd in dates:
        c = quick.day_courses(idx, dd)
        out.append({"date": dd.isoformat(), "label": quick_label(dd), "courses": c, "error": None if c else "Pas de page de journal pour le %s" % dd.strftime("%d/%m")})
    return out, note, None


def quick_label(d):
    return ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"][d.weekday()] + d.strftime(" %d/%m")


def _days_resp(name, d):
    days, note, err = day_info(name, d)
    if err:
        return jsonify(error=err), 400
    return jsonify(days=days, note=note, doc=name)


@app.post("/api/docs/<name>/quick-days")
def quick_days(name):
    if not doc_file(name).exists():
        return jsonify(error="Document introuvable"), 404
    return _days_resp(name, request.get_json(silent=True) or {})


def _days_for(d):
    name = d.get("doc") or journal_doc()
    if not name or not doc_file(name).exists():
        return jsonify(error="Aucun journal de classe trouvé dans PDM."), 404
    d = {**d, "marks": None}  # sans le document ouvert : on lit le brouillon enregistré
    return _days_resp(name, d)


@app.post("/api/quick-days")
def quick_days_api():
    return _days_for(request.get_json(silent=True) or {})


@app.post("/api/integration/quick-days")
def integration_quick_days():
    d = request.get_json(silent=True) or {}
    if d.get("user_id"):
        g.docs_dir = space_for(d.get("user_id"), d.get("user_role"))
    return _days_for(d)


@app.post("/api/quick")
def quick_api():
    d = request.get_json(silent=True) or {}
    out, code = run_quick(d.get("line", ""), d.get("today"), d.get("doc"), d.get("repeat") if isinstance(d.get("repeat"), list) else None, d.get("rows") if isinstance(d.get("rows"), list) else None)
    return jsonify(out), code


@app.post("/api/integration/quick")
def integration_quick():
    """DeepWell envoie la ligne tapée par la personne (raccourci Alt+J) ; elle est écrite dans son journal de classe."""
    d = request.get_json(silent=True) or {}
    if d.get("user_id"):
        g.docs_dir = space_for(d.get("user_id"), d.get("user_role"))
    out, code = run_quick(d.get("line", ""), d.get("today"), None, d.get("repeat") if isinstance(d.get("repeat"), list) else None, d.get("rows") if isinstance(d.get("rows"), list) else None)
    return jsonify(out), code


_CONTENT_CACHE = {}  # analyse du PDF gardée en mémoire (clé : fichier + date + taille) : rouvrir le mode « Éditer » est instantané


@app.get("/api/docs/<name>/content")
def doc_content(name):
    """Le contenu natif du PDF : paragraphes de texte et images, page par page.
    Une page qui résiste à l'analyse (PDF abîmé, scan étrange) est laissée vide au lieu de faire échouer tout le document."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    st = p.stat()
    key = (str(p), st.st_mtime_ns, st.st_size)
    hit = _CONTENT_CACHE.get(key)
    if hit is not None:
        return jsonify(pages=hit)
    try:
        doc = pymupdf.open(stream=p.read_bytes(), filetype="pdf")
    except Exception:
        return jsonify(error="Ce PDF ne peut pas être analysé (fichier illisible)."), 422
    try:
        try:
            usage = pe.image_usage(doc)
        except Exception:
            usage = {}
        pages = []
        for page in doc:
            try:
                blocks = pe.read_blocks(page)
                entry = {"blocks": blocks, "images": pe.read_images(page, usage), "graphics": pe.read_graphics(page, blocks)}
            except Exception:
                entry = {"blocks": [], "images": [], "graphics": []}
            pages.append(entry)
    finally:
        doc.close()
    for k in [k for k in _CONTENT_CACHE if k[0] == key[0]]:
        _CONTENT_CACHE.pop(k, None)
    if len(_CONTENT_CACHE) >= 6:
        _CONTENT_CACHE.pop(next(iter(_CONTENT_CACHE)))
    _CONTENT_CACHE[key] = pages
    return jsonify(pages=pages)


@app.get("/api/docs/<name>/clip/<kind>/<int:pno>/<x0>/<y0>/<x1>/<y1>.png")
def doc_clip(name, kind, pno, x0, y0, x1, y1):
    """Aperçu d'un morceau de page (formule, trait, image partagée...) pendant qu'on le déplace."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    try:
        bbox = [float(v) for v in (x0, y0, x1, y1)]
        png = pe.clip_png(p.read_bytes(), pno, kind if kind in ("text", "graphic", "graphic_rest", "shared", "inline") else "text", bbox)
    except Exception:
        return jsonify(error="Aperçu impossible"), 404
    return Response(png, mimetype="image/png", headers={"Cache-Control": "max-age=600"})


@app.get("/api/docs/<name>/image/<int:xref>")
def doc_image(name, xref):
    """Une image du PDF au format PNG (pour l'aperçu quand on la déplace)."""
    p = doc_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    doc = pymupdf.open(stream=p.read_bytes(), filetype="pdf")
    try:
        png = pe.image_png(doc, xref)
    except Exception:
        return jsonify(error="Image introuvable"), 404
    finally:
        doc.close()
    return Response(png, mimetype="image/png", headers={"Cache-Control": "max-age=3600"})


@app.delete("/api/docs/<name>")
def doc_delete(name):
    if name.lower().endswith(".pdmdoc"):
        return text_delete(name)
    p = doc_file(name)
    for f in (p, project_file(name), meta_file(name), thumb_file(name)):
        try:
            f.unlink(missing_ok=True)
        except OSError:
            pass
    m = read_dossiers()
    old = m.pop(p.name, None)
    if old is not None:
        remember(old.get("dossier", ""))
        write_dossiers(m)
    return jsonify(ok=True)


# ---------------------------------------------------------------- Documents texte (façon Word / Google Docs)
def text_file(name):
    raw = re.sub(r"\.pdmdoc$", "", (name or "").strip(), flags=re.I)
    raw = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", raw).strip(" .")[:120] or "Document"
    if raw.upper() in RESERVED:
        raw = "_" + raw
    return DOCS / (raw + ".pdmdoc")


def unique_text_name(stem):
    p, n = text_file(stem), 1
    base = p.name[:-7]
    while p.exists():
        n += 1
        p = DOCS / f"{base} ({n}).pdmdoc"
    return p.name


def _text_thumb(p):
    t = CACHE / (p.stem + ".txt.png")
    if not t.exists() or t.stat().st_mtime < p.stat().st_mtime:
        CACHE.mkdir(parents=True, exist_ok=True)
        t.write_bytes(textdocs.pdf_first_page_png(textdocs.html_to_pdf(p.read_text(encoding="utf-8"))))
    return t


@app.post("/api/texts")
def text_create():
    b = request.get_json(silent=True) or {}
    name = unique_text_name(str(b.get("name") or "Document sans titre"))
    (DOCS / name).write_text("", encoding="utf-8")
    where = norm_path(b.get("folder"))
    if where:
        m = read_dossiers()
        m[name] = {"dossier": where}
        write_dossiers(m)
        remember(where)
    return jsonify(name=name)


@app.post("/api/texts/import")
def text_import():
    """Ouvre un fichier Word (.docx) : il devient un document texte modifiable."""
    f = request.files.get("file")
    if f is None or not (f.filename or "").lower().endswith(".docx"):
        return jsonify(error="Choisissez un fichier Word (.docx)."), 400
    try:
        html = textdocs.docx_to_html(f.read())
    except Exception:
        return jsonify(error="Ce fichier Word n'a pas pu être lu."), 400
    name = unique_text_name(re.sub(r"\.docx$", "", f.filename, flags=re.I))
    (DOCS / name).write_text(html, encoding="utf-8")
    where = norm_path(request.form.get("folder"))
    if where:
        m = read_dossiers()
        m[name] = {"dossier": where}
        write_dossiers(m)
        remember(where)
    return jsonify(name=name)


@app.get("/api/texts/<name>")
def text_get(name):
    p = text_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    return jsonify(name=p.name, html=p.read_text(encoding="utf-8"), modified=p.stat().st_mtime)


@app.put("/api/texts/<name>")
def text_put(name):
    p = text_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    html = textdocs.sanitize_html((request.get_json(silent=True) or {}).get("html", ""))
    tmp = p.with_suffix(".tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(p)
    return jsonify(ok=True, saved=p.stat().st_mtime)


@app.post("/api/texts/<name>/rename")
def text_rename(name):
    p = text_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    want = str((request.get_json(silent=True) or {}).get("newName") or "").strip()
    if not want:
        return jsonify(error="Donnez un nom au document."), 400
    new = text_file(want)
    if new == p:
        return jsonify(ok=True, name=p.name)
    if new.exists():
        return jsonify(error=f"Un document « {new.name} » existe déjà"), 409
    p.rename(new)
    m = read_dossiers()
    if p.name in m:
        m[new.name] = m.pop(p.name)
        write_dossiers(m)
    return jsonify(ok=True, name=new.name)


def text_delete(name):
    p = text_file(name)
    p.unlink(missing_ok=True)
    (CACHE / (p.stem + ".txt.png")).unlink(missing_ok=True)
    m = read_dossiers()
    old = m.pop(p.name, None)
    if old is not None:
        remember(old.get("dossier", ""))
        write_dossiers(m)
    return jsonify(ok=True)


@app.get("/api/texts/<name>/thumb")
def text_thumb(name):
    p = text_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    try:
        png = _text_thumb(p).read_bytes()
    except Exception:
        return jsonify(error="Miniature impossible"), 404
    return Response(png, mimetype="image/png", headers={"Cache-Control": "max-age=60"})


@app.get("/api/texts/<name>/export")
def text_export(name):
    """?fmt=pdf (défaut) ou docx. Le document enregistré est exporté tel quel."""
    p = text_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    html, stem = p.read_text(encoding="utf-8"), p.name[:-7]
    from urllib.parse import quote
    if request.args.get("fmt") == "docx":
        data = textdocs.html_to_docx(html)
        mime, fn = "application/vnd.openxmlformats-officedocument.wordprocessingml.document", f"{stem}.docx"
    else:
        data, mime, fn = textdocs.html_to_pdf(html, stem), "application/pdf", f"{stem}.pdf"
    return Response(data, mimetype=mime, headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fn)}"})


@app.post("/api/texts/<name>/to-pdf")
def text_to_pdf(name):
    """Fabrique un vrai PDF dans Mes documents (à annoter ensuite), dans le même dossier. Le document texte reste modifiable."""
    p = text_file(name)
    if not p.exists():
        return jsonify(error="Document introuvable"), 404
    pdf = textdocs.html_to_pdf(p.read_text(encoding="utf-8"), p.name[:-7])
    out = unique_name(p.name[:-7] + ".pdf")
    (DOCS / out).write_bytes(pdf)
    where = norm_path((read_dossiers().get(p.name) or {}).get("dossier", ""))
    if where:
        m = read_dossiers()
        m[out] = {"dossier": where}
        write_dossiers(m)
    return jsonify(name=out)


# ---------------------------------------------------------------- AMPL (notes cachées, communes avec DeepWell)
COPION = _UserDir(".copion.json")  # copie des notes dans l'espace du compte : communes à tous les documents et à tous les appareils


def _copion_read():
    try:
        d = json.loads(COPION._p().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"items": [], "dirty": False}
    except (OSError, ValueError):
        return {"items": [], "dirty": False}


def _copion_clean(items):
    out = []
    for x in (items if isinstance(items, list) else [])[:100]:
        if not isinstance(x, dict):
            continue
        text = x.get("text") if isinstance(x.get("text"), str) else ""
        name = x.get("name") if isinstance(x.get("name"), str) else ""
        out.append({"name": name.strip()[:60], "text": text[:20000], **({"empty": True} if not text.strip() else {})})
    while out and out[-1].get("empty"):
        out.pop()
    return out


def _copion_dw(method, items=None):
    """Aller-retour avec DeepWell (serveur à serveur). Renvoie la liste, ou None si DeepWell est absent ou injoignable."""
    import urllib.request
    d, base = _dw_session(), deepwell_url()
    if not d or not base:
        return None
    body = json.dumps({"items": items or []}).encode() if method == "PUT" else None
    req = urllib.request.Request(f"{base}/api/integration/copion?user_id={quote(str(d['id']))}", data=body, method=method,
                                 headers={"X-PDM-Key": integration_key(), "X-DW": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read()).get("items", [])
    except Exception:
        return None


@app.route("/api/copion", methods=["GET", "PUT"])
def copion_relay():
    """Notes cachées du compte. Une copie vit toujours dans l'espace du compte (communes à tous les documents) ; DeepWell reste la
    référence quand il répond. Si l'envoi vers DeepWell échoue, la copie est marquée « à envoyer » et repart au prochain échange."""
    cur = _copion_read()
    if request.method == "PUT":
        items = _copion_clean((request.get_json(silent=True) or {}).get("items"))
        sent = _copion_dw("PUT", items)
        if sent is not None:
            items = _copion_clean(sent)
        write_json_atomic(COPION._p(), {"items": items, "dirty": sent is None})
        return jsonify(items=items, synced=sent is not None)
    if cur.get("dirty"):  # une modification n'est pas encore partie : on la renvoie d'abord
        sent = _copion_dw("PUT", cur.get("items"))
        if sent is not None:
            items = _copion_clean(sent); write_json_atomic(COPION._p(), {"items": items, "dirty": False})
            return jsonify(items=items, synced=True)
        return jsonify(items=cur.get("items", []), synced=False)
    got = _copion_dw("GET")
    if got is not None:
        items = _copion_clean(got); write_json_atomic(COPION._p(), {"items": items, "dirty": False})
        return jsonify(items=items, synced=True)
    return jsonify(items=cur.get("items", []), synced=False)


# ---------------------------------------------------------------- Intégration DeepWell
@app.get("/api/integration/key")
def integration_key_get():
    """La clé à recopier dans DeepWell (Réglages → Google Drive → PDM). Réservé à l'utilisateur connecté."""
    return jsonify(key=integration_key())


@app.post("/api/integration/key/renew")
def integration_key_renew():
    """Nouvelle clé : l'ancienne cesse de fonctionner (à recopier dans DeepWell)."""
    return jsonify(key=integration_key(new=True))


CREDITS_FILE = ROOT_DOCS / ".credits.json"  # crédits des notes de version, écrits dans DeepWell et copiés ici


@app.post("/api/integration/credits")
def integration_credits():
    c = (request.get_json(silent=True) or {}).get("credits")
    if not isinstance(c, dict):
        return jsonify(error="Crédits invalides"), 400
    t = lambda v, n: v.strip()[:n] if isinstance(v, str) else ""
    out = {"lines": [{"label": t(l.get("label"), 60), "value": t(l.get("value"), 300)} for l in (c.get("lines") or [])[:20] if isinstance(l, dict)],
           "quote": t(c.get("quote"), 500), "quote_author": t(c.get("quote_author"), 100)}
    CREDITS_FILE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return jsonify(ok=True)


@app.get("/api/credits")
def api_credits():
    try:
        return jsonify(json.loads(CREDITS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return jsonify(lines=[], quote="", quote_author="")


@app.post("/api/integration/link")
def integration_link():
    """DeepWell dit où il se trouve : c'est la seule adresse vers laquelle PDM renvoie pour se connecter."""
    u = str((request.get_json(silent=True) or {}).get("deepwell_url") or "").strip().rstrip("/")
    if not re.match(r"^https?://[^\s/]+$", u):
        return jsonify(error="Adresse invalide"), 400
    LINK_FILE.write_text(u, encoding="utf-8")
    return jsonify(ok=True)


@app.get("/api/integration/ping")
def integration_ping():
    return jsonify(ok=True, app="PDM", version=VERSION)


@app.post("/api/integration/docs")
def integration_add_doc():
    """DeepWell dépose un PDF de cours : champs « file », « folder » (année/matière/chapitre) et « source » (identifiant côté DeepWell,
    pour ne jamais créer de doublon si la demande est rejouée). Renvoie le nom du document dans PDM."""
    if request.form.get("user_id"):  # le document va dans l'espace de la personne qui l'a demandé dans DeepWell
        g.docs_dir = space_for(request.form.get("user_id"), request.form.get("user_role"))
    f = request.files.get("file")
    source = str(request.form.get("source") or "")[:200]
    folder = norm_path(request.form.get("folder"))
    if folder.split("/")[0] != ROOT_SCOLAIRE:
        folder = norm_path(f"{ROOT_SCOLAIRE}/{folder}")
    if f is None:
        return jsonify(error="Aucun fichier reçu"), 400
    m = read_dossiers()
    if source:
        for name, info in m.items():
            if info.get("source") == source and (DOCS / name).exists():
                return jsonify(name=name, folder=norm_path(info.get("dossier", "")), existing=True)
    data = f.read()
    try:
        annotations_json(data)
    except Exception:
        return jsonify(error="Ce fichier n'est pas un PDF valide"), 400
    name = unique_name(f.filename or "document.pdf")
    (DOCS / name).write_bytes(data)
    m[name] = {"dossier": folder, "source": source}
    write_dossiers(m)
    remember(folder)
    return jsonify(name=name, folder=folder, existing=False)


LOGO_FILE = ROOT_DOCS / ".logo_deepwell.svg"       # logo choisi dans DeepWell (fond de l'accueil) ; absent = logo de base


@app.post("/api/integration/logo")
def integration_logo():
    """DeepWell envoie l'icône choisie dans ses réglages (SVG). Vide = on revient au logo de base."""
    svg = str((request.get_json(silent=True) or {}).get("svg") or "")
    if not svg.strip():
        LOGO_FILE.unlink(missing_ok=True)
        return jsonify(ok=True, custom=False)
    svg = _normalize_logo(svg)            # accepte aussi un fichier .svg complet (prologue xml, sans xmlns…)
    low = svg.lower()
    if len(svg) > 4_000_000 or not low.lstrip().startswith("<svg") or "<script" in low or "<foreignobject" in low or re.search(r"\son\w+\s*=", low):
        return jsonify(error="Logo refusé"), 400
    LOGO_FILE.write_text(svg, encoding="utf-8")
    return jsonify(ok=True, custom=True)


@app.get("/home-logo.svg")
def home_logo():
    """Fond de l'accueil : le logo envoyé par DeepWell, sinon celui de base (static/home-bg.svg)."""
    path = LOGO_FILE if LOGO_FILE.exists() else Path(app.static_folder) / "home-bg.svg"
    try:
        svg = _normalize_logo(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        svg = _normalize_logo((Path(app.static_folder) / "home-bg.svg").read_text(encoding="utf-8"))
    resp = Response(svg, mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


def _normalize_logo(svg):
    """Un SVG collé tel quel dans une page s'affiche sans « xmlns » ni taille, mais pas en image de fond (Chrome / Chrome OS le laisse vide) :
    on ajoute ce qui manque, sans toucher au dessin."""
    svg = svg.lstrip("\ufeff \t\r\n")
    svg = re.sub(r"^<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!DOCTYPE[^>]*>\s*", "", svg, count=1, flags=re.I)
    m = re.search(r"<svg\b[^>]*>", svg, flags=re.I)
    if not m:
        return svg
    tag, add = m.group(0), ""
    if "xmlns=" not in tag:
        add += ' xmlns="http://www.w3.org/2000/svg"'
    if "xlink:" in svg and "xmlns:xlink=" not in tag:
        add += ' xmlns:xlink="http://www.w3.org/1999/xlink"'
    if not re.search(r"\sviewBox\s*=", tag, flags=re.I):
        w = re.search(r"\swidth\s*=\s*[\"']?([\d.]+)(?:px)?[\"']?", tag)
        h = re.search(r"\sheight\s*=\s*[\"']?([\d.]+)(?:px)?[\"']?", tag)
        add += f' viewBox="0 0 {w.group(1)} {h.group(1)}"' if (w and h) else ' viewBox="0 0 512 512"'
    if not re.search(r"\swidth\s*=", tag) or not re.search(r"\sheight\s*=", tag):
        add += ' width="512" height="512"' if not re.search(r"\swidth\s*=", tag) and not re.search(r"\sheight\s*=", tag) else ""
    return svg[:m.start()] + tag[:4] + add + tag[4:] + svg[m.end():] if add else svg


# ---- Sauvegardes ----
# Automatique : une copie par jour de tout le dossier des documents (tous les comptes), 7 jours gardés, dans .backups/.
# Manuelle : chacun télécharge un zip de son propre espace.
BACKUP_KEEP = 7
_BACKUP_SKIP = {".cache", ".backups", ".cle_integration", ".deepwell_url", ".logo_deepwell.svg", ".credits.json"}
_backup_lock = threading.Lock()
_backup_checked = 0.0


def _zip_tree(zf, root, skip, only_top=None):
    for f in sorted(root.rglob("*")):
        rel = f.relative_to(root)
        if not f.is_file() or rel.parts[0] in skip or f.name.endswith(".tmp"):
            continue
        zf.write(f, rel.as_posix())


def make_daily_backup():
    """Crée la copie du jour si elle n'existe pas encore (sans bloquer le site : lancé en arrière-plan)."""
    day = time.strftime("%Y-%m-%d")
    out = ROOT_DOCS / ".backups" / f"pdm-{day}.zip"
    if out.exists():
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".zip.tmp")
    try:
        if tmp.exists() and time.time() - tmp.stat().st_mtime < 3600:
            return  # un autre processus la prépare
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
            _zip_tree(zf, ROOT_DOCS, _BACKUP_SKIP)
        tmp.replace(out)
        for old in sorted(out.parent.glob("pdm-*.zip"))[:-BACKUP_KEEP]:
            old.unlink(missing_ok=True)
    except OSError:
        tmp.unlink(missing_ok=True)


@app.before_request
def daily_backup_trigger():
    global _backup_checked
    if time.time() - _backup_checked < 1800 or request.path.startswith("/static/"):
        return
    _backup_checked = time.time()
    if _backup_lock.acquire(blocking=False):
        def run():
            try:
                make_daily_backup()
            finally:
                _backup_lock.release()
        threading.Thread(target=run, daemon=True).start()


@app.get("/api/backup/info")
def backup_info():
    files = sorted((ROOT_DOCS / ".backups").glob("pdm-*.zip")) if (ROOT_DOCS / ".backups").exists() else []
    last = files[-1] if files else None
    return jsonify(count=len(files), keep=BACKUP_KEEP, last=last.stem[4:] if last else None, size=last.stat().st_size if last else 0)


@app.get("/api/backup.zip")
def backup_download():
    """Un zip de vos documents (ceux de votre espace), prêt à être conservé ailleurs."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        _zip_tree(zf, Path(str(DOCS)), _BACKUP_SKIP | {".espaces", ".proprio"})
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=f"sauvegarde-pdm-{time.strftime('%Y-%m-%d')}.zip")


migrate_dossiers()


if __name__ == "__main__":
    # Lancement local (lancer.bat). Sur le serveur, c'est gunicorn qui démarre le site (voir le Dockerfile).
    app.run(debug=(ENVIRONMENT != "production"), port=5000)
