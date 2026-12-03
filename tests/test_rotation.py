import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf, app


def base():
    d = pymupdf.open(); d.new_page(); b = d.tobytes(); d.close(); return b


def ink_bbox(pdf):
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    pix = doc[0].get_pixmap(dpi=72, colorspace=pymupdf.csGRAY)
    xs, ys = [], []
    for y in range(pix.height):
        for x in range(pix.width):
            if pix.pixel(x, y)[0] < 200:
                xs.append(x); ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def test_zone_tournee_se_relit_et_se_dessine_tournee():
    t = {"page": 1, "x0": 100, "y0": 100, "x1": 300, "y1": 130, "paras": [[{"t": "Texte tourné"}]], "font": "helv", "size": 18, "color": "#000000", "align": 0, "fill": None, "border": False, "rot": 90}
    out, _ = app.annotate(base(), {"textboxes": [t]})
    doc = pymupdf.open(stream=out, filetype="pdf")
    _, _, tbs, _ = app.read_annotations(doc)
    assert tbs[0]["rot"] == 90 and abs(tbs[0]["x1"] - 300) < 1 and abs(tbs[0]["y1"] - 130) < 1  # rectangle non tourné conservé
    x0, y0, x1, y1 = ink_bbox(out)
    assert (y1 - y0) > (x1 - x0) * 2, (x0, y0, x1, y1)  # le texte est devenu vertical
    flat, _ = app.annotate(base(), {"textboxes": [{**t, "rot": 0}]})
    a0, b0, a1, b1 = ink_bbox(flat)
    assert (a1 - a0) > (b1 - b0) * 2  # sans rotation : horizontal


def test_forme_tournee_relue():
    s = {"page": 1, "kind": "rect", "x0": 100, "y0": 100, "x1": 220, "y1": 140, "stroke": "#e03131", "width": 2, "fill": None, "rot": 45}
    out, _ = app.annotate(base(), {"shapes": [s]})
    doc = pymupdf.open(stream=out, filetype="pdf")
    _, _, _, shp = app.read_annotations(doc)
    assert len(shp) == 1 and shp[0]["kind"] == "rect" and shp[0]["rot"] == 45 and shp[0]["x0"] == 100 and shp[0]["x1"] == 220
    out2, _ = app.annotate(out, {"shapes": shp})  # un second enregistrement ne duplique ni ne perd rien
    _, _, _, shp2 = app.read_annotations(pymupdf.open(stream=out2, filetype="pdf"))
    assert len(shp2) == 1 and shp2[0]["rot"] == 45


def test_page_tournee_aller_retour():
    d = pymupdf.open(); pg = d.new_page(); pg.set_rotation(90); b = d.tobytes(); d.close()
    W, H = pymupdf.open(stream=b, filetype="pdf")[0].rect.width, pymupdf.open(stream=b, filetype="pdf")[0].rect.height
    t = {"page": 1, "x0": 100, "y0": 80, "x1": 260, "y1": 110, "paras": [[{"t": "Vue"}]], "font": "helv", "size": 14, "color": "#000000", "align": 0, "fill": None, "border": False}
    hl = {"page": 1, "rects": [[50, 200, 150, 220]], "color": "#ffe066"}
    sh = {"page": 1, "kind": "line", "x0": 40, "y0": 40, "x1": 200, "y1": 90, "stroke": "#e03131", "width": 2, "fill": None}
    out, _ = app.annotate(b, {"textboxes": [t], "highlights": [hl], "shapes": [sh]})
    h2, _, tbs, shp = app.read_annotations(pymupdf.open(stream=out, filetype="pdf"))
    for a, c in zip([100, 80, 260, 110], [tbs[0][k] for k in ("x0", "y0", "x1", "y1")]):
        assert abs(a - c) < 0.5, (tbs[0])
    assert not tbs[0].get("rot")
    assert all(abs(a - c) < 0.5 for a, c in zip(hl["rects"][0], h2[0]["rects"][0])), h2
    assert all(abs(sh[k] - shp[0][k]) < 0.5 for k in ("x0", "y0", "x1", "y1")), shp
