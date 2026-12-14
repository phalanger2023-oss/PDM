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


def course_token(t):
    """Code du cours d'une ligne du journal. « DC étude » (jeudi, vendredi) s'appelle « étude », comme le mercredi."""
    if re.match(r"^DC\s+[ée]tude\b", t.strip(), re.I):
        return "étude"
    return re.split(r"\s+", t, 1)[0]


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
            tok = course_token(t)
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
    cx = first_line[0][0] - 2 if first_line else 280.0  # le trait part du code du cours
    cy = ((first_line[0][3] - first_line[0][1]) / 2 + 1) if first_line else 8.0
    strike = [[round(cx, 1), round(r[1] + cy, 1), round(x1, 1), round(r[1] + cy, 1)] for r in row_rects]
    return {"ok": True, "page": day["page"], "strike": strike, "rect": row_rects[0], "row_rects": row_rects, "date": date.isoformat(), "rows": rows, "existing": existing}


def day_courses(idx, date):
    """Les cours d'un jour pour le tableau « /rempli » : [{key, rows: nombre de périodes}] dans l'ordre de la page."""
    if date not in idx:
        return None
    day = idx[date]
    found = []
    for bb, t in day["lines"]:
        if bb[0] < 270 or SLOT.match(t) or re.match(r"^\d{2}h\d{2}", t) or "..." in t:
            continue
        tok = course_token(t)
        if re.match(r"^[A-Za-zÀ-ÿ0-9]{1,6}$", tok) and not tok.isdigit():
            found.append((bb[1], tok.upper(), _row_of(day, (bb[1] + bb[3]) / 2)))
    found.sort()
    out = []
    for _y, code, row in found:
        if out and out[-1]["key"] == code and row == out[-1]["last"] + 1:
            out[-1]["rows"] += 1
            out[-1]["last"] = row
        else:
            out.append({"key": code, "rows": 1, "last": row, "row": row})
    return [{"key": c["key"], "rows": c["rows"], "row": c["row"], "periods": list(range(c["row"], c["row"] + c["rows"]))} for c in out]


# ---------- Ligne tapée -> éléments à écrire (même syntaxe que static/quick.js) ----------
WEEK = {"lun": 0, "mar": 1, "mer": 2, "jeu": 3, "ven": 4, "sam": 5, "dim": 6}
_WD = r"(?:lun(?:di)?|mar(?:di)?|mer(?:credi)?|jeu(?:di)?|ven(?:dredi)?|sam(?:edi)?|dim(?:anche)?)\.?"
_MOD = r"(?:\s+(?:prochain|pro|pass[eé]e?|dernier|s[+-]\d{1,2}))?"
DAY_RE = re.compile(r"^(aujourd'?hui|auj|avant-?hier|hier|apr[eè]s-?demain|ap-?demain|demain|" + _WD + _MOD + r"(?=\s|$)|[+-]\d{1,3}|\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?)(?=\s|$)\s*", re.I)


def resolve_day(tok, today):
    t = re.sub(r"\s+", " ", (tok or "").lower().strip())
    if not t or t.startswith("auj"):
        return today
    if re.match(r"^avant-?hier$", t):
        return today - dt.timedelta(days=2)
    if t == "hier":
        return today - dt.timedelta(days=1)
    if t == "demain":
        return today + dt.timedelta(days=1)
    if re.match(r"^ap(r[eè]s)?-?demain$", t):
        return today + dt.timedelta(days=2)
    m = re.match(r"^([+-])(\d{1,3})$", t)
    if m:
        return today + dt.timedelta(days=int(m.group(2)) * (1 if m.group(1) == "+" else -1))
    m = re.match(r"^([a-zé]+)\.?(?: (prochain|pro|pass[eé]e?|dernier|s[+-]\d{1,2}))?$", t)
    if m and m.group(1)[:3] in WEEK:
        w = WEEK[m.group(1)[:3]]
        mod = m.group(2)
        if not mod:
            return today - dt.timedelta(days=(today.weekday() - w) % 7)  # le plus récent, aujourd'hui compris
        monday = today - dt.timedelta(days=today.weekday())
        off = 1 if mod in ("prochain", "pro") else (-1 if mod[0] in "pd" else int(mod[1:]))
        return monday + dt.timedelta(days=w + 7 * off)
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


CMD_RE = re.compile(r"^/\s*(étude|etude|annul[ée]?|barre[rz]?)\s*", re.I)


def parse_line(line, today):
    """« ven EN idioms ; MATH test » -> ([{date, key, text, fallback}], erreur)."""
    items, cur, fb = [], today, True
    for seg in re.split(r"\s*[;\n]\s*", str(line)):
        seg = seg.strip()
        if not seg:
            continue
        cmd = None
        if seg.startswith("/"):
            mc = CMD_RE.match(seg)
            if not mc:
                return [], "Commande inconnue : %s (essaie /étude CODE ou /rempli jour)" % seg.split()[0]
            cmd, seg = "strike", seg[mc.end():]
        m = DAY_RE.match(seg)
        if m:
            d = resolve_day(m.group(1), today)
            if d is None:
                return [], "Date non comprise : " + m.group(1)
            cur, fb = d, bool(re.match(r"^auj", m.group(1), re.I))
            seg = seg[m.end():]
        if cmd:
            key = seg.strip()
            if not key or " " in key:
                return [], "/étude : indique le cours (exemple : /étude ven EN)"
            items.append({"date": cur, "key": int(key) if key.isdigit() else key, "text": "", "cmd": cmd, "fallback": fb})
            continue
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


def strike_state(state, res):
    """Barre (ou rétablit) les périodes d'un cours annulé : un trait par période. Renvoie True si barré, False si rétabli."""
    page = res["page"]
    shapes = state.setdefault("shapes", [])

    def same(sh, st):
        return sh.get("page") == page and sh.get("kind") == "line" and abs(sh.get("y0", -99) - st[1]) < 3 and abs(sh.get("x0", -99) - st[0]) < 8
    present = [sh for sh in shapes if any(same(sh, st) for st in res["strike"])]
    if present:
        state["shapes"] = [sh for sh in shapes if sh not in present]
        return False
    z = max([0] + [float(t.get("z") or 0) for t in state.get("textboxes", [])] + [float(t.get("z") or 0) for t in shapes])
    for k, st in enumerate(res["strike"]):
        shapes.append({"page": page, "kind": "line", "x0": st[0], "y0": st[1], "x1": st[2], "y1": st[3], "stroke": "#444444", "width": 1.6, "fill": None, "z": z + 1 + k})
    return True


def parse_days(text, today):
    """« ven mar demain » -> ([dates], erreur) pour /rempli (sans rien : aujourd'hui)."""
    t, out = str(text or "").strip(), []
    while t:
        m = DAY_RE.match(t)
        if not m:
            return [], "Jour non compris : " + t.split()[0]
        d = resolve_day(m.group(1), today)
        if d is None:
            return [], "Date non comprise : " + m.group(1)
        out.append(d)
        t = t[m.end():].strip()
    return (out or [today]), None


def day_filled(idx, date, marks):
    """Vrai si le jour porte déjà quelque chose : texte écrit à la main dans le PDF après un code (« MATH ex 3 »), ou une
    marque (texte / trait) du brouillon, `marks` = [(page, y)]. Un jour avec seulement les codes est vide."""
    day = idx[date]
    for bb, t in day["lines"]:
        if bb[0] < 270 or SLOT.match(t) or re.match(r"^\d{1,2}h\d{2}", t) or "..." in t:
            continue
        if len(t.split()) > 1:
            return True
    return any(pg == day["page"] and day["top"] <= y < day["bottom"] for pg, y in marks)


def empty_days_until(idx, end, marks, limit=20, scan=200):
    """Les jours d'école jusqu'à `end` (compris) qui n'ont encore rien : (liste triée, nombre ignorés car déjà remplis, reste non listé)."""
    out, skipped, looked, more = [], 0, 0, False
    for d in sorted((x for x in idx if x <= end), reverse=True):
        looked += 1
        if looked > scan:
            break
        if not day_courses(idx, d):
            continue
        if day_filled(idx, d, marks):
            skipped += 1
            continue
        if len(out) >= limit:
            more = True
            break
        out.append(d)
    return sorted(out), skipped, more
