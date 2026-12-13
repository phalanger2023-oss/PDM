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
