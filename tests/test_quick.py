import datetime as dt
import pymupdf
import quick
from tests.quickfix import make


def idx(tmp_path):
    p = tmp_path / "j.pdf"; make(str(p))
    d = pymupdf.open(str(p)); i = quick.build_index(d); d.close(); return i


def test_double_period_is_one_box(tmp_path):
    i = idx(tmp_path)
    r = quick.locate(i, dt.date(2026, 12, 14), "math")
    assert r["ok"] and r["rows"] == [1, 2] and r["page"] == 1
    assert r["rect"][3] - r["rect"][1] > 45 and r["rect"][0] >= 322


def test_second_day_and_number_key(tmp_path):
    i = idx(tmp_path)
    r = quick.locate(i, dt.date(2026, 12, 15), "EN")
    assert r["ok"] and r["rows"] == [9]
    r2 = quick.locate(i, dt.date(2026, 12, 15), 3)
    assert r2["ok"] and r2["rows"] == [3]


def test_unknown_code_lists_codes(tmp_path):
    r = quick.locate(idx(tmp_path), dt.date(2026, 12, 14), "P90")
    assert not r["ok"] and "MATH" in r["codes"]


def test_fallback_to_previous_day(tmp_path):
    r = quick.locate(idx(tmp_path), dt.date(2026, 12, 19), "FR", fallback=True)
    assert r["ok"] and r["date"] == "2026-12-16" and r["page"] == 2
    assert not quick.locate(idx(tmp_path), dt.date(2026, 12, 19), "FR")["ok"]


def test_parse_line():
    today = dt.date(2026, 12, 14)  # un lundi
    items, err = quick.parse_line("EN idioms ex 4 ; ven MATH test ; 3 devoir ; 12/12 HST la révolution", today)
    assert err is None and [i["date"] for i in items] == [today, dt.date(2026, 12, 11), dt.date(2026, 12, 11), dt.date(2026, 12, 12)]
    assert items[0]["fallback"] and items[0]["key"] == "EN" and items[2]["key"] == 3 and items[3]["text"] == "la révolution"
    assert quick.parse_line("hier FR x", today)[0][0]["date"] == dt.date(2026, 12, 13)
    assert quick.parse_line("1/2 FR x", today)[0][0]["date"] == dt.date(2027, 2, 1)  # janvier-juillet = année suivante
    assert quick.parse_line("MATH", today)[1] and quick.parse_line("", today)[1]
    assert quick.parse_line("32/13 FR x", today)[1].startswith("Date non comprise")


def test_add_to_state_merges_same_line(tmp_path):
    i = idx(tmp_path)
    r = quick.locate(i, dt.date(2026, 12, 14), "MATH")
    st = {"textboxes": [], "shapes": []}
    quick.add_to_state(st, r, "test"); quick.add_to_state(st, r, "exercices")
    assert len(st["textboxes"]) == 1 and st["textboxes"][0]["paras"][0] == [{"t": "test"}, {"t": " ; exercices"}]
    quick.add_to_state(st, quick.locate(i, dt.date(2026, 12, 15), "EN"), "idioms")
    assert len(st["textboxes"]) == 2 and st["textboxes"][1]["z"] > st["textboxes"][0]["z"]


def test_tolerant_code_names(tmp_path):
    i = idx(tmp_path)
    d = dt.date(2026, 12, 14)  # MATH EN HST RL
    for k in ("MATH", "math", "Math", "Maths", "MTH", "mth", "MAth"):
        r = quick.locate(i, d, k)
        assert r["ok"] and r["rows"] == [1, 2], (k, r)
    assert quick.locate(i, d, "histoire")["rows"] == [4, 5] and quick.locate(i, d, "mathématiques")["rows"] == [1, 2]
    assert not quick.locate(i, d, "anglais")["ok"]  # rien à voir avec un code du jour : on ne devine pas
    assert quick.locate(i, d, "hst")["rows"] == [4, 5]
    d2 = dt.date(2026, 12, 15)  # SC et SCS le même jour
    assert quick.locate(i, d2, "SC")["rows"] == [3, 4] and quick.locate(i, d2, "SCS")["rows"] == [7, 8]
    amb = quick.locate(i, d2, "sci")
    assert amb["ok"] and amb["rows"] == [3, 4]  # SCI -> SC (abréviation), pas SCS
    assert not quick.locate(i, d2, "S")["ok"]
