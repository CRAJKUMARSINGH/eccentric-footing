import pytest

from struds.codes import tables


def test_every_grade_row_is_full_length():
    for row in tables.TAU_C.values():
        assert len(row) == len(tables.PT_BREAKS)


def test_rows_are_monotonic():
    for grade, row in tables.TAU_C.items():
        assert list(row) == sorted(row), f"M{grade} row not monotonic"


def test_grade_order_is_ordered():
    for i in range(len(tables.PT_BREAKS)):
        col = [tables.TAU_C[g][i] for g in sorted(tables.TAU_C)]
        assert col == sorted(col), f"column {i} not ordered by grade"


def test_table_20_is_discrete_and_rises_with_grade():
    keys = sorted(tables.TAU_C_MAX)
    assert [tables.TAU_C_MAX[k] for k in keys] == sorted(tables.TAU_C_MAX[k] for k in keys)

@pytest.mark.parametrize("grade,pt,expected", [
    (30, 2.50, 0.91), (30, 2.75, 0.94), (30, 3.00, 0.96),
    (35, 2.75, 0.96), (35, 3.00, 0.99), (40, 3.00, 1.01),
])
def test_upper_table_19_values(grade, pt, expected):
    assert tables.TAU_C[grade][tables.PT_BREAKS.index(pt)] == expected
