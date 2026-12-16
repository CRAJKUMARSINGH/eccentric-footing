import pytest

from tools.std_sections import (advanced, dims_in_std, digest, discover,
                                sections_in_std, shape, snapshot)

STD = """\
UNIT METER KN
MEMBER PROPERTY
1 TO 8 TAKE B230x450
9 TO 12 B 230 X 450
13 TO 16 C230*450
CONSTANTS
MATERIAL CONCRETE ALL
"""


@pytest.mark.parametrize("label,expected", [
    ("B230x450", ("B", "230", "450")),
    ("b 230 X 450", ("B", "230", "450")),
    ("C230*450", ("C", "230", "450")),
    ("B230×450", ("B", "230", "450")),
    ("nonsense", None),
    (None, None),
])
def test_shape_accepts_strings_and_normalises(label, expected):
    assert shape(label) == expected


def test_shape_accepts_a_match_tuple():
    assert shape(("B", "230", "450")) == ("B", "230", "450")
    assert shape(("B", "230")) is None


def test_sections_reads_property_blocks(tmp_path):
    path = tmp_path / "m.std"
    path.write_text(STD, encoding="utf-8")
    assert sections_in_std(path) == {("B", "230", "450"), ("C", "230", "450")}


def test_sections_ignores_outside_the_block(tmp_path):
    path = tmp_path / "m.std"
    path.write_text("B400x600 in a comment\nMEMBER PROPERTY\n1 TAKE C230x450\n", encoding="utf-8")
    assert sections_in_std(path) == {("C", "230", "450")}


def test_sections_of_a_missing_file_is_empty(tmp_path):
    assert sections_in_std(tmp_path / "absent.std") == set()
    assert sections_in_std(None) == set()


INDIAN_STD = """\
MEMBER PROPERTIES INDIAN
1 TO 2 4 PRI YD 0.450 ZD 0.230
3 5 PRI YD 0.230 ZD 0.300
CONSTANTS
E 22360680.000 ALL
"""


def test_dims_reads_indian_property_blocks(tmp_path):
    path = tmp_path / "m.std"
    path.write_text(INDIAN_STD, encoding="utf-8")
    assert dims_in_std(path) == {(230, 450), (230, 300)}


def test_dims_of_a_missing_file_is_empty(tmp_path):
    assert dims_in_std(tmp_path / "absent.std") == set()
    assert dims_in_std(None) == set()


def test_discover_finds_a_new_file(tmp_path):
    before = snapshot(tmp_path)
    (tmp_path / "out.std").write_text(STD, encoding="utf-8")
    assert discover(tmp_path, before) == str(tmp_path / "out.std")


def test_discover_ignores_the_excluded_model(tmp_path):
    (tmp_path / "model.std").write_text(STD, encoding="utf-8")
    before = snapshot(tmp_path)
    (tmp_path / "model.std").write_text(STD + "\n* touched\n", encoding="utf-8")
    assert discover(tmp_path, before, exclude=(str(tmp_path / "model.std"),)) is None


def test_discover_prefers_the_newest(tmp_path):
    before = snapshot(tmp_path)
    older = tmp_path / "a.std"
    older.write_text(STD, encoding="utf-8")
    newer = tmp_path / "b.std"
    newer.write_text(STD, encoding="utf-8")
    import os
    os.utime(older, (1, 1))
    assert discover(tmp_path, before) == str(newer)


def test_advanced_detects_a_touched_file(tmp_path):
    model = tmp_path / "m.std"
    model.write_text(STD, encoding="utf-8")
    before = snapshot(tmp_path)
    import os
    import time
    os.utime(model, (time.time() + 10, time.time() + 10))
    assert advanced(before, str(model)) is True


def test_advanced_is_false_for_an_untouched_file(tmp_path):
    model = tmp_path / "m.std"
    model.write_text(STD, encoding="utf-8")
    assert advanced(snapshot(tmp_path), str(model)) is False


def test_advanced_is_true_for_an_absent_snapshot_entry(tmp_path):
    model = tmp_path / "m.std"
    model.write_text(STD, encoding="utf-8")
    assert advanced({}, str(model)) is True


def test_advanced_is_false_for_a_missing_file(tmp_path):
    assert advanced({}, str(tmp_path / "gone.std")) is False
    assert advanced({}, None) is False


def test_digest_is_stable_and_content_bound(tmp_path):
    path = tmp_path / "m.std"
    path.write_text(STD, encoding="utf-8")
    first = digest(path)
    assert digest(path) == first
    path.write_text(STD + "\n* touched\n", encoding="utf-8")
    assert digest(path) != first
