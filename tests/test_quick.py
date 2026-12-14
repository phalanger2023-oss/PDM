import datetime as dt
import pymupdf
import quick
from tests.quickfix import make


def idx(tmp_path):
    p = tmp_path / "j.pdf"; make(str(p))
    d = pymupdf.open(str(p)); i = quick.build_index(d); d.close(); return i


def test_double_period_has_one_zone_per_hour(tmp_path):
    i = idx(tmp_path)
    r = quick.locate(i, dt.date(2026, 12, 14), "math")
    assert r["ok"] and r["rows"] == [1, 2] and r["page"] == 1
    assert len(r["row_rects"]) == 2 and r["row_rects"][1][1] > r["row_rects"][0][3] and r["row_rects"][0][0] >= 322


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


def test_same_course_again_goes_to_second_hour(tmp_path):
    i = idx(tmp_path)
    r = quick.locate(i, dt.date(2026, 12, 14), "MATH")  # 2 heures
    st = {"textboxes": [], "shapes": []}
    assert quick.add_to_state(st, r, "test") == 0 and quick.add_to_state(st, r, "exercices") == 1
    assert len(st["textboxes"]) == 2 and st["textboxes"][1]["y0"] > st["textboxes"][0]["y0"]
    assert quick.add_to_state(st, r, "encore") == 1 and len(st["textboxes"]) == 2  # plus de place : à la suite
    assert st["textboxes"][1]["paras"][0] == [{"t": "exercices"}, {"t": " ; encore"}]
    assert quick.add_to_state(st, r, "x", only_free=True) is None  # répétition : rien à faire
    one = quick.locate(i, dt.date(2026, 12, 14), "EN")  # 1 heure
    st2 = {"textboxes": []}
    assert quick.add_to_state(st2, one, "a") == 0 and quick.add_to_state(st2, one, "b", only_free=True) is None
    assert quick.add_to_state(st2, one, "b") == 0 and st2["textboxes"][0]["paras"][0] == [{"t": "a"}, {"t": " ; b"}]
    quick.add_to_state(st2, quick.locate(i, dt.date(2026, 12, 15), "EN"), "idioms")
    assert len(st2["textboxes"]) == 2 and st2["textboxes"][1]["z"] > st2["textboxes"][0]["z"]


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


def test_new_day_words_and_weeks():
    t = dt.date(2026, 12, 16)  # mercredi
    r = lambda k: quick.resolve_day(k, t)
    assert r("demain") == dt.date(2026, 12, 17) and r("après-demain") == dt.date(2026, 12, 18) and r("apres-demain") == dt.date(2026, 12, 18)
    assert r("avant-hier") == dt.date(2026, 12, 14) and r("+3") == dt.date(2026, 12, 19) and r("-2") == dt.date(2026, 12, 14)
    assert r("vendredi") == dt.date(2026, 12, 11) and r("ven prochain") == dt.date(2026, 12, 25) and r("mar passé") == dt.date(2026, 12, 8) and r("lun s+2") == dt.date(2026, 12, 28)
    items, err = quick.parse_line("ven prochain EN idioms ; /étude demain MATH", t)
    assert not err and items[0]["date"] == dt.date(2026, 12, 25) and items[0]["key"] == "EN" and items[0]["text"] == "idioms"
    assert items[1]["cmd"] == "strike" and items[1]["date"] == dt.date(2026, 12, 17) and items[1]["key"] == "MATH"
    assert quick.parse_line("/zut x", t)[1]
    assert quick.parse_days("ven mar demain", t)[0] == [dt.date(2026, 12, 11), dt.date(2026, 12, 15), dt.date(2026, 12, 17)]


def test_strike_toggle_and_day_courses(tmp_path):
    i = idx(tmp_path)
    r = quick.locate(i, dt.date(2026, 12, 14), "MATH")
    assert len(r["strike"]) == 2
    st = {"textboxes": [], "shapes": []}
    assert quick.strike_state(st, r) is True and len(st["shapes"]) == 2 and st["shapes"][0]["kind"] == "line" and st["shapes"][0]["y0"] == st["shapes"][0]["y1"]
    assert quick.strike_state(st, r) is False and st["shapes"] == []
    c = quick.day_courses(i, dt.date(2026, 12, 14))
    assert [(x["key"], x["rows"]) for x in c] == [("MATH", 2), ("EN", 1), ("HST", 2), ("RL", 2)], c
    assert c[0]["periods"] == [1, 2] and quick.day_courses(i, dt.date(2020, 1, 1)) is None


def test_empty_days_until_skips_filled(tmp_path):
    i = idx(tmp_path)
    end = dt.date(2026, 12, 16)
    days, skipped, more = quick.empty_days_until(i, end, [])
    assert days == [dt.date(2026, 12, 14), dt.date(2026, 12, 15), dt.date(2026, 12, 16)] and skipped == 0 and not more
    mon = i[dt.date(2026, 12, 14)]
    days, skipped, _ = quick.empty_days_until(i, end, [(mon["page"], mon["top"] + 60)])  # lundi à moitié rempli (un seul texte)
    assert dt.date(2026, 12, 14) not in days and skipped == 1 and len(days) == 2
    assert quick.empty_days_until(i, dt.date(2026, 12, 15), [])[0] == [dt.date(2026, 12, 14), dt.date(2026, 12, 15)]
    assert quick.empty_days_until(i, dt.date(2026, 12, 15), [], limit=1)[0] == [dt.date(2026, 12, 15)]


def test_dc_etude_is_called_etude(tmp_path):
    p = tmp_path / "e.pdf"
    doc = pymupdf.open(); page = doc.new_page(width=595.5, height=842.25)
    page.insert_text((200, 46), "Jeudi 17 décembre 2026", fontsize=10)
    for k in range(1, 4):
        page.insert_text((255, 33 + 25 + (k - 1) * 28.6 + 8), str(k), fontsize=9)
    page.insert_text((283, 70), "DC étude", fontsize=12)
    page.insert_text((283, 99), "MATH", fontsize=12)
    doc.save(str(p)); doc.close()
    d = pymupdf.open(str(p)); i = quick.build_index(d); d.close()
    r = quick.locate(i, dt.date(2026, 12, 17), "étude")
    assert r["ok"] and r["rows"] == [1]
    assert [c["key"] for c in quick.day_courses(i, dt.date(2026, 12, 17))] == ["ÉTUDE", "MATH"] or [c["key"] for c in quick.day_courses(i, dt.date(2026, 12, 17))] == ["étude".upper(), "MATH"]
    assert not quick.locate(i, dt.date(2026, 12, 17), "DC")["ok"]
