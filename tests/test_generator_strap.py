import pytest

import generate_edge_footing_designs as gen
from struds.components import eccentric_footing as ef


def _plain(**kw):
    a = dict(P_kN=200.0, net_sbc_kpa=250.0, df_mm=1800.0,
             position="edge_y", outer_overhang_mm=50.0, iterate=False)
    a.update(kw)
    return ef.design(**a)


def test_no_row_for_a_centre_pad():
    assert gen.strap_row("P1", _plain(position="center"), 2000.0) is None


def test_no_row_below_the_band():
    assert gen.strap_row("P1", _plain(outer_overhang_mm=500.0), 2000.0) is None


def test_row_for_an_over_band_pad():
    row = gen.strap_row("P1", _plain(outer_overhang_mm=700.0), 2000.0)
    assert row["pad"] == "P1"
    assert row["governing"] is None


def test_row_carries_the_plain_setback():
    row = gen.strap_row("P1", _plain(outer_overhang_mm=700.0), 2000.0)
    assert row["e_mm"] > 0


def test_missing_rear_gap_is_recorded_not_raised():
    row = gen.strap_row("P1", _plain(outer_overhang_mm=700.0), None)
    assert row["governing"] == "no_rear_gap"


def test_a_rejected_strap_records_its_reason(tmp_path):
    row = gen.strap_row("P1", _plain(P_kN=900.0, outer_overhang_mm=700.0), 5500.0)
    assert row["governing"] == "rear_uplift"
    assert "lifts" in row["reason"]


def test_summary_writes_a_header_with_no_rows(tmp_path):
    path = tmp_path / "s.csv"
    gen.write_strap_summary([], path)
    assert path.read_text().strip() == ",".join(gen.STRAP_COLUMNS)


def test_summary_counts_only_designed_rows(tmp_path):
    rows = [{"pad": "P1", "governing": None}, {"pad": "P2", "governing": "rear_uplift"}]
    assert gen.write_strap_summary(rows, tmp_path / "s.csv") == 1


def test_summary_writes_a_header_with_no_rows(tmp_path):
    path = tmp_path / "s.csv"
    gen.write_strap_summary([], path)
    assert path.read_text().strip() == ",".join(gen.STRAP_COLUMNS)


def test_summary_counts_only_designed_rows(tmp_path):
    rows = [{"pad": "P1", "governing": None}, {"pad": "P2", "governing": "rear_uplift"}]
    assert gen.write_strap_summary(rows, tmp_path / "s.csv") == 1
