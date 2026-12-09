"""Shared fixture model for golden sheet tests."""
from __future__ import annotations

from struds.draw.detail_junction import JunctionDetail
from struds.draw.dispatch import Model
from struds.draw.grid import GridFrame


def fixture_model() -> Model:
    return Model(
        frame=GridFrame.from_axes("ABC", "1,2,3"),
        columns=[
            {"mark": "C1", "grid": "A1", "b": 230, "d": 450, "group": "CG-1",
             "main_bars": "8-T16", "ties": "T8@150",
             "bar_marks": [("C-01", 16, 8)], "cover": 40},
            {"mark": "C2", "grid": "B1", "b": 230, "d": 450, "group": "CG-1",
             "main_bars": "8-T16", "ties": "T8@150",
             "bar_marks": [("C-01", 16, 8)], "cover": 40},
            {"mark": "C3", "grid": "C1", "b": 380, "d": 450, "group": "CG-2",
             "main_bars": "10-T20", "ties": "T8@150",
             "bar_marks": [("C-02", 20, 10)], "cover": 40},
        ],
        beams=[
            {"mark": "B1", "grid_from": "A1", "grid_to": "B1", "b": 230, "d": 450,
             "group": "BG-1", "main_bars_top": "4-T16", "main_bars_bot": "2-T16",
             "stirrups": "T8@150", "bar_marks": [("B-01", 16, 6)]},
            {"mark": "B2", "grid_from": "B1", "grid_to": "C1", "b": 230, "d": 450,
             "group": "BG-1", "main_bars_top": "4-T16", "main_bars_bot": "2-T16",
             "stirrups": "T8@150", "bar_marks": [("B-01", 16, 6)]},
        ],
        slabs=[
            {"mark": "S1", "group": "SG-1", "thick": 150, "span_a": 3810,
             "span_b": 4060, "top_x": "10-T12@200", "bot_x": "8-T12@200",
             "top_y": "10-T12@200", "bot_y": "8-T12@200"},
            {"mark": "S2", "group": "SG-1", "thick": 150, "span_a": 3810,
             "span_b": 4060, "top_x": "10-T12@200", "bot_x": "8-T12@200",
             "top_y": "10-T12@200", "bot_y": "8-T12@200"},
        ],
        footings=[
            {"mark": "F1", "group": "FG-1", "l": 1500, "w": 1500, "d": 750,
             "under": "C1", "sbc": 250, "bars_x": "8-T12@150",
             "bars_y": "8-T12@150", "bar_marks": [("F-01", 12, 16)]},
            {"mark": "F2", "group": "FG-2", "l": 2200, "w": 2300, "d": 900,
             "under": "C2", "sbc": 250, "bars_x": "10-T12@180",
             "bars_y": "10-T12@180", "bar_marks": [("F-02", 12, 20)]},
            {"mark": "F3", "group": "FG-3", "l": 1150, "w": 1200, "d": 600,
             "under": "C3", "sbc": 250, "bars_x": "6-T12@150",
             "bars_y": "6-T12@150", "bar_marks": [("F-03", 12, 12)]},
        ],
        bbs=[
            {"mark": "C-01", "dia": 16, "count": 8, "shape": "COLUMN_MAIN",
             "length": 4200, "weight": 6.62},
            {"mark": "B-01", "dia": 16, "count": 6, "shape": "BEAM_MAIN",
             "length": 3900, "weight": 4.70},
            {"mark": "F-01", "dia": 12, "count": 16, "shape": "FOOTING_BAR",
             "length": 1400, "weight": 2.53},
        ],
        junction=JunctionDetail("C1", "B1", 230, 450, 230, 450, 25, 750, 16, "CH-1"),
        project="P-101", rev="R1", approver="A. Singh",
    )
