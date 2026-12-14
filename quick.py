"""Saisie rapide pour un journal de classe : retrouve, pour une date et un code de cours (ou un numéro de
période), la zone où écrire dans le PDF. Aucun horaire n'est « codé en dur » : on lit les codes déjà écrits
dans la page (MATH, EN, HST…), donc ça marche pour n'importe quel horaire."""
import datetime as dt
import re
import unicodedata

import pymupdf

MONTHS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
          "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}
HEAD = re.compile(r"^(?:Lundi|Mardi|Mercredi|Jeudi|Vendredi|Samedi|Dimanche) (\d{1,2})(?:er)? (\w+) (\d{4})$", re.I)
SLOT = re.compile(r"^(10|[1-9])(?:\s|$)")


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _subseq(a, b):
    it = iter(b)
    return all(c in it for c in a)


def match_level(key, code):
    """1 = identique, 2 = l'un commence par l'autre (Maths/MATH), 3 = abréviation (MTH/MATH) ; 0 = rien."""
    if key == code:
        return 1
    if len(key) < 2 or len(code) < 2:
        return 0
    if key.startswith(code) or code.startswith(key):
        return 2
    if key[0] == code[0] and (_subseq(key, code) or _subseq(code, key)):
        return 3
    return 0


def _page_days(page, pno):
    """Les jours d'une page : {date: {page, top, bottom, slots, lines, width}} (analyse fine, ~0,2 s par page)."""
    lines = []
    for b in page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]:  # sans les images : bien plus rapide
        for l in b.get("lines", []):
            for sp in l["spans"]:  # un élément par morceau de texte : robuste si plusieurs sont sur la même ligne
                t = sp["text"].strip()
                if t:
                    lines.append((tuple(sp["bbox"]), t))
    heads = []
    for bb, t in lines:
        m = HEAD.match(t)
        if m and m.group(2).lower() in MONTHS:
            heads.append((bb[1], dt.date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))))
    heads.sort()
    out = {}
    for i, (hy, date) in enumerate(heads):
        bottom = heads[i + 1][0] if i + 1 < len(heads) else page.rect.height
        blk = [(bb, t) for bb, t in lines if hy < bb[1] < bottom]
        slots = [(int(SLOT.match(t).group(1)), (bb[1] + bb[3]) / 2) for bb, t in blk if SLOT.match(t) and bb[2] - bb[0] < 90 and 200 < bb[0] < 300]
        slots.sort(key=lambda s: s[1])
        out[date] = {"page": pno, "top": hy, "bottom": bottom, "slots": slots, "lines": blk, "width": page.rect.width}
    return out


class LazyIndex:
    """Index d'un journal : la liste des dates se lit vite (texte brut, ~0,2 s même pour 126 pages) ; une page n'est
    analysée finement que quand on en a besoin, puis gardée en mémoire."""

    def __init__(self, path):
        self.path = path
        self.pages = {}  # date -> numéro de page
        self.days = {}   # date -> analyse fine (à la demande)
        doc = pymupdf.open(str(path))
        try:
            for pno, page in enumerate(doc, 1):
                for line in page.get_text("text").splitlines():
                    m = HEAD.match(line.strip())
                    if m and m.group(2).lower() in MONTHS:
                        self.pages[dt.date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))] = pno
        finally:
            doc.close()

    def __contains__(self, date):
        return date in self.pages

    def __iter__(self):
        return iter(self.pages)

    def __len__(self):
        return len(self.pages)

    def __getitem__(self, date):
        if date not in self.days:
            pno = self.pages[date]
            doc = pymupdf.open(str(self.path))
            try:
                self.days.update(_page_days(doc[pno - 1], pno))
            finally:
                doc.close()
        return self.days[date]


def build_index(doc):
    """Index complet (tests, petits PDF). Pour un vrai journal, voir LazyIndex."""
    idx = {}
    for pno, page in enumerate(doc, 1):
        idx.update(_page_days(page, pno))
    return idx


def _row_of(day, y):
    """Numéro de la période la plus proche de la hauteur y."""
    if not day["slots"]:
        return None
    return min(day["slots"], key=lambda s: abs(s[1] - y))[0]


def locate(idx, date, key, fallback=False):
    """Renvoie {ok, page, rect, date, rows, ...} ou {ok: False, error}."""
    if date not in idx:
        if fallback:
            before = [d for d in idx if d <= date]
            if not before:
                return {"ok": False, "error": "Aucune page de journal à cette date"}
            date = max(before)
        else:
            return {"ok": False, "error": "Pas de page pour le %s" % date.strftime("%d/%m")}
    day = idx[date]
    slots = dict(day["slots"] and [(n, y) for n, y in day["slots"]])
    codes = []
    rows = None
    first_line = None
    if isinstance(key, int) or (isinstance(key, str) and key.isdigit()):
        n = int(key)
        if n not in slots:
            return {"ok": False, "error": "Période %s introuvable le %s" % (n, date.strftime("%d/%m")), "date": date.isoformat()}
        rows = [n]
        ys = slots[n]
        # une ligne native éventuelle sur cette période (pour écrire après)
        near = [(bb, t) for bb, t in day["lines"] if bb[0] > 270 and abs((bb[1] + bb[3]) / 2 - ys) < 12 and not SLOT.match(t) and not re.match(r"^\d{1,2}h\d{2}", t)]
        first_line = near[0] if near else None
    else:
        k = norm(key)
        cand = []  # (jeton normalisé, ligne) pour chaque code écrit ce jour-là
        for bb, t in day["lines"]:
            if bb[0] < 270 or SLOT.match(t) or re.match(r"^\d{2}h\d{2}", t) or "..." in t:
                continue
            tok = re.split(r"\s+", t, 1)[0]
            if re.match(r"^[A-Za-zÀ-ÿ0-9]{1,6}$", tok) and not tok.isdigit():
                codes.append(tok.upper())
                cand.append((norm(tok), bb, t))
        best = min([match_level(k, c) or 9 for c, _b, _t in cand], default=9)
        names = sorted({c for c, _b, _t in cand if (match_level(k, c) or 9) == best}) if best < 9 else []
        if len(names) > 1:
            return {"ok": False, "error": "« %s » peut être %s le %s : précise" % (key, " ou ".join(n.upper() for n in names), date.strftime("%d/%m")), "codes": sorted(set(codes)), "date": date.isoformat()}
        found = []
        for c, bb, t in cand:
            if names and c == names[0]:
                found.append((_row_of(day, (bb[1] + bb[3]) / 2), bb, t))
        if not found:
            return {"ok": False, "error": "« %s » n'est pas dans le journal du %s" % (key, date.strftime("%d/%m")),
                    "codes": sorted(set(codes)), "date": date.isoformat()}
        found.sort(key=lambda f: f[1][1])
        r0 = found[0][0]
        rows = [r0]
        for r, _bb, _t in found[1:]:  # périodes consécutives du même cours : une seule zone
            if r == rows[-1] + 1:
                rows.append(r)
            elif r > rows[-1] + 1:
                break
        first_line = (found[0][1], found[0][2])
    y_first = slots[rows[0]]
    y_last = slots[rows[-1]]
    pitch = 28.6
    if len(day["slots"]) > 1:
        ys = [y for _, y in day["slots"]]
        pitch = (ys[-1] - ys[0]) / (len(ys) - 1)
    # début horizontal : après le code (et après le texte déjà écrit sur cette ligne)
    x0 = 322.0
    existing = ""
    if first_line:
        bb, t = first_line
        x0 = max(x0, bb[2] + 6)
        existing = t
    x1 = day["width"] - 28
    if x1 - x0 < 60:
        return {"ok": False, "error": "Plus de place sur la ligne du %s" % date.strftime("%d/%m"), "date": date.isoformat()}
    top = y_first - pitch / 2 + 3
    if first_line:  # on aligne le texte sur la ligne du code (même hauteur)
        top = first_line[0][1] - 1.5
    # une zone par période : le texte s'écrit sur la première, et peut être répété sur les suivantes (cours de 2 heures)
    row_rects = [[round(x0, 1), round(top + k * pitch, 1), round(x1, 1), round(top + k * pitch + pitch - 3, 1)] for k in range(len(rows))]
    return {"ok": True, "page": day["page"], "rect": row_rects[0], "row_rects": row_rects, "date": date.isoformat(), "rows": rows, "existing": existing}


# ---------- Ligne tapée -> éléments à écrire (même syntaxe que static/quick.js) ----------
WEEK = {"lun": 0, "mar": 1, "mer": 2, "jeu": 3, "ven": 4, "sam": 5, "dim": 6}
DAY_RE = re.compile(r"^(aujourd'?hui|auj|hier|lun|mar|mer|jeu|ven|sam|dim|\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?)(?=\s|$)\s*", re.I)


def resolve_day(tok, today):
    t = (tok or "").lower().rstrip(".")
    if not t or t.startswith("auj"):
        return today
    if t == "hier":
        return today - dt.timedelta(days=1)
    if t[:3] in WEEK and t[0].isalpha():
        return today - dt.timedelta(days=(today.weekday() - WEEK[t[:3]]) % 7)  # le plus récent, aujourd'hui compris
    m = re.match(r"^(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?$", t)
    if not m:
        return None
    day, mon = int(m.group(1)), int(m.group(2))
    if m.group(3):
        year = int(m.group(3))
        year += 2000 if year < 100 else 0
    else:  # année scolaire : août à décembre = année de départ, janvier à juillet = année suivante
        start = today.year if today.month >= 8 else today.year - 1
        year = start if mon >= 8 else start + 1
    try:
        return dt.date(year, mon, day)
    except ValueError:
        return None


def parse_line(line, today):
    """« ven EN idioms ; MATH test » -> ([{date, key, text, fallback}], erreur)."""
    items, cur, fb = [], today, True
    for seg in re.split(r"\s*[;\n]\s*", str(line)):
        seg = seg.strip()
        if not seg:
            continue
        m = DAY_RE.match(seg)
        if m:
            d = resolve_day(m.group(1), today)
            if d is None:
                return [], "Date non comprise : " + m.group(1)
            cur, fb = d, bool(re.match(r"^auj", m.group(1), re.I))
            seg = seg[m.end():]
        parts = re.match(r"^(\S+)\s+(.+)$", seg, re.S)
        if not parts:
            return [], "« %s » : il manque le texte (exemple : EN idioms ex 4)" % seg
        key = int(parts.group(1)) if re.match(r"^\d{1,2}$", parts.group(1)) else parts.group(1)
        items.append({"date": cur, "key": key, "text": parts.group(2).strip(), "fallback": fb})
    return (items, None) if items else ([], "Rien à écrire")


def new_textbox(res, text, z):
    x0, y0, x1, y1 = res["rect"]
    return {"page": res["page"], "x0": x0, "y0": y0, "x1": x1, "y1": y1, "paras": [[{"t": text}]], "font": "helv", "size": 12, "color": "#000000",
            "align": 0, "fill": None, "border": False, "lh": 1.2, "z": z, "autow": False}


def _box_at(state, page, rect):
    for t in state.get("textboxes", []):
        if t.get("page") == page and not t.get("native") and abs(t.get("y0", -99) - rect[1]) < 6 and abs(t.get("x0", -99) - rect[0]) <= 6:
            return t
    return None


def free_row(state, res):
    """Première période du cours où rien n'est encore écrit (None si toutes sont prises)."""
    for k, r in enumerate(res["row_rects"]):
        if _box_at(state, res["page"], r) is None:
            return k
    return None


def add_to_state(state, res, text, row=None, only_free=False):
    """Écrit le texte dans le brouillon et renvoie le numéro de période utilisé (0 = première heure du cours).
    Un cours déjà rempli ce jour-là passe à sa période suivante (cours de 2 heures) ; s'il n'y en a plus, le texte
    s'ajoute à la suite du dernier (ou rien du tout avec `only_free`, pour la répétition)."""
    tbs = state.setdefault("textboxes", [])
    if row is None:
        row = free_row(state, res)
        if row is None:
            if only_free:
                return None
            row = len(res["row_rects"]) - 1
    rect = res["row_rects"][row]
    t = _box_at(state, res["page"], rect)
    if t is not None:
        last = t["paras"][-1]
        base = "".join(r.get("t", "") for r in last)
        last.append({"t": (" ; " if base else "") + text})
        return row
    z = max([0] + [float(t.get("z") or 0) for t in tbs] + [float(t.get("z") or 0) for t in state.get("shapes", [])]) + 1
    tbs.append(new_textbox({**res, "rect": rect}, text, z))
    return row
