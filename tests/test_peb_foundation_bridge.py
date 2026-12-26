"""PEB foundation bridge: estimate path, request mapping, design results."""
from __future__ import annotations

import pytest

pytest.importorskip("struds.api")

from peb.foundation import (  # noqa: E402
    collect_support_loads,
    design_footings_for_peb,
    estimate_support_loads,
    reactions_for_envelope,
    to_design_requests,
)
from peb.schema import validate  # noqa: E402


@pytest.fixture(scope="module")
def s01():
    from peb import samples
    key, _title, data = next(
        r for r in samples.build_inputs() if r[0] == "s01_warehouse")
    clean = {k: v for k, v in data.items() if k not in ("_note", "title")}
    return validate(clean)


def test_estimate_two_supports(s01):
    loads = estimate_support_loads(s01)
    assert len(loads) == 2
    assert all(sl.N_kN > 0 for sl in loads)
    assert loads[0].source == "estimated-portal"


def test_collect_prefers_estimate_without_outdir(s01):
    loads = collect_support_loads(s01, None)
    assert [sl.source for sl in loads] == ["estimated-portal"] * len(loads)


def test_to_requests_shape(s01):
    loads = estimate_support_loads(s01)
    reqs = to_design_requests(s01, loads)
    assert len(reqs) == len(loads)
    assert reqs[0].loads.N == loads[0].N_kN
    assert reqs[0].loads.Hx == loads[0].Hx_kN
    assert reqs[0].column.bx >= 300
    assert reqs[0].constraints.position == "interior"


def test_design_footings_dry_run(s01):
    out = design_footings_for_peb(s01, out_dir=None)
    assert out["source"] == "estimated-portal"
    assert out["n_requests"] == 2
    assert len(out["results"]) + len(out["errors"]) == out["n_requests"]
    for res in out["results"]:
        assert res.L > 0 and res.B > 0 and res.D >= 300
    for err in out["errors"]:
        assert err["node"] in (1, 5)
        assert err["error"]


def test_envelope_reaction_rows(s01):
    out = design_footings_for_peb(s01, out_dir=None)
    rows = reactions_for_envelope(out)
    assert len(rows) == len(out["support_loads"])
    assert all({"node", "N", "Mx", "My"} <= set(r) for r in rows)
