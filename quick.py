"""Saisie rapide pour un journal de classe : retrouve, pour une date et un code de cours (ou un numéro de
période), la zone où écrire dans le PDF. Aucun horaire n'est « codé en dur » : on lit les codes déjà écrits
dans la page (MATH, EN, HST…), donc ça marche pour n'importe quel horaire."""
import datetime as dt
import re
import unicodedata

MONTHS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
          "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}
HEAD = re.compile(r"^(?:Lundi|Mardi|Mercredi|Jeudi|Vendredi|Samedi|Dimanche) (\d{1,2})(?:er)? (\w+) (\d{4})$", re.I)
SLOT = re.compile(r"^(10|[1-9])(?:\s|$)")


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def build_index(doc):
    """{date: {page, top, bottom, slots:[(num, centre_y)], lines:[(bbox, texte)], width}}"""
    idx = {}
    for pno, page in enumerate(doc, 1):
        lines = []
        for b in page.get_text("dict")["blocks"]:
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
        for i, (hy, date) in enumerate(heads):
            bottom = heads[i + 1][0] if i + 1 < len(heads) else page.rect.height
            blk = [(bb, t) for bb, t in lines if hy < bb[1] < bottom]
            slots = [(int(SLOT.match(t).group(1)), (bb[1] + bb[3]) / 2) for bb, t in blk if SLOT.match(t) and bb[2] - bb[0] < 90 and 200 < bb[0] < 300]
            slots.sort(key=lambda s: s[1])
            idx[date] = {"page": pno, "top": hy, "bottom": bottom, "slots": slots, "lines": blk, "width": page.rect.width}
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
        found = []
        for bb, t in day["lines"]:
            if bb[0] < 270 or SLOT.match(t) or re.match(r"^\d{2}h\d{2}", t) or "..." in t:
                continue
            tok = re.split(r"\s+", t, 1)[0]
            if re.match(r"^[A-Za-zÀ-ÿ0-9]{1,6}$", tok) and not tok.isdigit():
                codes.append(tok.upper())
            if norm(tok) == k:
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
    rect = [round(x0, 1), round(top, 1), round(x1, 1), round(max(y_last + pitch / 2 - 3, top + 16), 1)]
    return {"ok": True, "page": day["page"], "rect": rect, "date": date.isoformat(), "rows": rows, "existing": existing}
