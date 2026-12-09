"""Shared fixture model for golden sheet tests.

Rows are dispatch.Row (dict + attribute access) carrying every key the
schedule tables, plan renderers and section renderers read.
"""
from __future__ import annotations

from struds.draw import (sect_beam, sect_column, sect_footing, sect_slab)
from struds.draw.detail_junction import JunctionDetail
from struds.draw.dispatch import Model, Row
from struds.draw.grid import GridFrame


def fixture_model() -> Model:
    frame = GridFrame.from_axes("ABC", "1,2,3")

    columns = [
        Row(mark="C1", grid="A1", b=230, d=450, group="CG-1",
            main_bars="8-T16", ties="T8@150", cover=40,
            bar_marks=[("C-01", 16, 8), ("C-02", 8, 12)],
            size="230x450", levels="0.000-3.300", grade="M20", main="8-T16",
            splice="-", bbs="C-01,C-02", kg=12.4,
            section=sect_column.ColumnSection(
                "C1", 230, 450, 40,
                [("C-01", 16, 8), ("C-01", 16, 8)], ("C-02", 8, 150))),
        Row(mark="C2", grid="B1", b=230, d=450, group="CG-1",
            main_bars="8-T16", ties="T8@150", cover=40,
            bar_marks=[("C-01", 16, 8), ("C-02", 8, 12)],
            size="230x450", levels="0.000-3.300", grade="M20", main="8-T16",
            splice="-", bbs="C-01,C-02", kg=12.4,
            section=sect_column.ColumnSection(
                "C2", 230, 450, 40,
                [("C-01", 16, 8), ("C-01", 16, 8)], ("C-02", 8, 150))),
        Row(mark="C3", grid="C1", b=380, d=450, group="CG-2",
            main_bars="10-T20", ties="T8@150", cover=40,
            bar_marks=[("C-03", 20, 10), ("C-04", 8, 16)],
            size="380x450", levels="0.000-3.300", grade="M25", main="10-T20",
            splice="-", bbs="C-03,C-04", kg=21.7,
            section=sect_column.ColumnSection(
                "C3", 380, 450, 40,
                [("C-03", 20, 10), ("C-03", 20, 10)], ("C-04", 8, 150))),
    ]

    beams = [
        Row(mark="B1", grid_from="A1", grid_to="B1", b=230, d=450,
            group="BG-1", top=("B-01", 16, 150), bottom=("B-02", 16, 150),
            stirrup_zones=[(0.0, 0.2, "B-03", 8, 150), (0.8, 1.0, "B-03", 8, 150)],
            span="A1-B1", size="230x450", stirrups="T8@150", cover=30, kg=18.2,
            section=sect_beam.BeamSection(
                "B1", 230, 450, 30, ("B-01", 16, 150), ("B-02", 16, 150),
                ("B-03", 8, 150))),
        Row(mark="B2", grid_from="B1", grid_to="C1", b=230, d=450,
            group="BG-1", top=("B-01", 16, 150), bottom=("B-02", 16, 150),
            stirrup_zones=[(0.0, 0.2, "B-03", 8, 150), (0.8, 1.0, "B-03", 8, 150)],
            span="B1-C1", size="230x450", stirrups="T8@150", cover=30, kg=18.2,
            section=sect_beam.BeamSection(
                "B2", 230, 450, 30, ("B-01", 16, 150), ("B-02", 16, 150),
                ("B-03", 8, 150))),
    ]

    slabs = [
        Row(mark="S1", group="SG-1", thick=150, span_a=3810, span_b=4060,
            corners=["A1", "B1", "B2", "A2"], supports=["B1", "B2"],
            lap_axis="x", panel="A1-B2", grade="M20", cover=20, kg=64.0,
            bx="10-T12@200", by="10-T12@200", tx="-", ty="-",
            bottom_x=("S-01", 12, 200), bottom_y=("S-02", 12, 200),
            top_x=None, top_y=None,
            section=sect_slab.SlabSection(
                "S1", 150, 20, 4060, ("S-01", 12, 200), None)),
        Row(mark="S2", group="SG-1", thick=150, span_a=3810, span_b=4060,
            corners=["B1", "C1", "C2", "B2"], supports=["B2", "C1"],
            lap_axis="x", panel="B1-C2", grade="M20", cover=20, kg=64.0,
            bx="10-T12@200", by="10-T12@200", tx="-", ty="-",
            bottom_x=("S-01", 12, 200), bottom_y=("S-02", 12, 200),
            top_x=None, top_y=None,
            section=sect_slab.SlabSection(
                "S2", 150, 20, 4060, ("S-01", 12, 200), None)),
    ]

    footings = [
        Row(mark="F1", grid="A1", l=1500, w=1500, d=750, col_b=230, col_d=230,
            group="FG-1", cover=50, under="C1", sbc=250, depth=750,
            size="1500x1500", grade="M20", mesh="8-T12@150 c/c both ways", kg=22.5,
            mesh_x=("F-01", 12, 150), mesh_y=("F-01", 12, 150),
            section=sect_footing.FootingSection(
                "F1", 1500, 750, 230, 50, ("F-01", 12, 150))),
        Row(mark="F2", grid="B1", l=2200, w=2300, d=900, col_b=230, col_d=450,
            group="FG-2", cover=50, under="C2", sbc=250, depth=900,
            size="2200x2300", grade="M25", mesh="10-T12@180 c/c both ways", kg=41.8,
            mesh_x=("F-02", 12, 180), mesh_y=("F-02", 12, 180),
            section=sect_footing.FootingSection(
                "F2", 2200, 900, 230, 50, ("F-02", 12, 180))),
        Row(mark="F3", grid="C1", l=1150, w=1200, d=600, col_b=380, col_d=450,
            group="FG-3", cover=50, under="C3", sbc=250, depth=600,
            size="1150x1200", grade="M20", mesh="6-T12@150 c/c both ways", kg=12.1,
            mesh_x=("F-03", 12, 150), mesh_y=("F-03", 12, 150),
            section=sect_footing.FootingSection(
                "F3", 1150, 600, 380, 50, ("F-03", 12, 150))),
    ]

    bbs = [
        Row(mark="C-01", dia=16, shape="COLUMN_MAIN", len="4200", count=16,
            element="C1,C2", kg=6.62),
        Row(mark="B-01", dia=16, shape="BEAM_TOP", len="3900", count=6,
            element="B1,B2", kg=4.70),
        Row(mark="F-01", dia=12, shape="FOOTING_MESH", len="1400", count=24,
            element="F1", kg=2.53),
    ]

    return Model(
        frame=frame, columns=columns, beams=beams, slabs=slabs,
        footings=footings, bbs=bbs,
        junction=JunctionDetail("C1", "B1", 230, 450, 450, 25, 750, 16, "CH-1"),
        project="P-101", rev="R1", approver="A. Singh",
    )
