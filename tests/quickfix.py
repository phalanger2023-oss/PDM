"""PDF de test imitant un journal de classe : deux jours par page, périodes 1 à 10, codes de cours déjà écrits."""
import pymupdf


def make(path):
    doc = pymupdf.open()
    days = [("Lundi 14 décembre 2026", {1: "MATH", 2: "MATH", 3: "EN", 4: "HST", 5: "HST", 7: "RL", 8: "RL"}),
            ("Mardi 15 décembre 2026", {1: "GEO", 2: "GEO", 3: "SC", 4: "SC", 7: "SCS", 8: "SCS", 9: "EN"})]
    page = doc.new_page(width=595.5, height=842.25)
    for i, (title, codes) in enumerate(days):
        top = 35 + i * 309
        page.insert_text((200, top + 11), title, fontsize=10)
        for k in range(1, 11):
            y = top + 25 + (k - 1) * 28.6
            page.insert_text((255, y + 8), str(k), fontsize=9)
            page.insert_text((262, y + 8), "08h25-09h10", fontsize=5)
            if k in codes:
                page.insert_text((283, y + 12), codes[k], fontsize=12)
    page2 = doc.new_page(width=595.5, height=842.25)
    page2.insert_text((200, 46), "Mercredi 16 décembre 2026", fontsize=10)
    for k in range(1, 5):
        page2.insert_text((255, 33 + 25 + (k - 1) * 28.6 + 8), str(k), fontsize=9)
    page2.insert_text((283, 70), "FR", fontsize=12)
    doc.save(path)
    doc.close()
