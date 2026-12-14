import pdfedit


class Sp:
    def length(self, t, size):
        return len(t) * size * 0.5


def test_hanging_indent_on_wrapped_list_item():
    resolve = lambda r: Sp()
    lines = pdfedit.layout([[{"t": "• un deux trois quatre cinq six sept huit"}]], 60, 10, resolve)
    assert len(lines) > 1
    items = pdfedit.place(lines, 60, 10, 1.2, 0, 10)
    first_x = min(i[1] for i in items if i[2] == 10)
    later = [i for i in items if i[2] > 10]
    assert later and min(i[1] for i in later) == 10.0   # « • » = 2 caractères = 10 pt
    assert first_x == 0.0


def test_plain_paragraph_unchanged():
    lines = pdfedit.layout([[{"t": "un deux trois quatre cinq six sept huit"}]], 60, 10, lambda r: Sp())
    items = pdfedit.place(lines, 60, 10, 1.2, 0, 10)
    assert min(i[1] for i in items) == 0.0
