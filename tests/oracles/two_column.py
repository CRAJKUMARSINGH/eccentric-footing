#!/usr/bin/env python3
"""ORACLE - teaching reference only. Production path: struds.api / struds.components.

An independent, dependency-free implementation of the combined-footing service
pressure diagram, demoted from ``src/struds/components/two_column.py`` by the
week-3 parallel-calculator audit. It exists so the differential test can check
the shared solver in ``struds.components.contact`` against something that
shares none of its code.

Do not fix bugs here. Fix them in ``src/struds/components/contact.py`` and, if
the oracle disagrees, decide which one is wrong before touching either.

Superseded in the product path by ``combined_footing.design`` / ``strap_footing.design``,
which call the shared solver and add the ULS section checks.
"""
from __future__ import annotations

from math import isfinite


def positive(**values):
    for key, value in values.items():
        if (
            not isinstance(value, (float, int))
            or isinstance(value, bool)
            or not isfinite(value)
            or value <= 0
        ):
            raise ValueError(f"{key} must be positive and finite.")


def combined(length_m, width_m, x1_m, x2_m, p1_kn, p2_kn, gross_allowable_kpa, weight_kn=0):
    positive(
        length_m=length_m,
        width_m=width_m,
        x1_m=x1_m,
        x2_m=x2_m,
        p1_kn=p1_kn,
        p2_kn=p2_kn,
        gross_allowable_kpa=gross_allowable_kpa,
    )
    if not 0 < x1_m < x2_m < length_m or not isfinite(weight_kn) or weight_kn < 0:
        raise ValueError(
            "Place both column loads in order inside the pad and use nonnegative centered weight."
        )
    force = p1_kn + p2_kn + weight_kn
    center = length_m / 2
    eccentricity = (p1_kn * (x1_m - center) + p2_kn * (x2_m - center)) / force
    contact = min(length_m, 3 * (center - abs(eccentricity)))
    if contact <= 0:
        raise ValueError("The resultant is outside the footing.")
    if contact == length_m:
        average = force / (length_m * width_m)
        factor = 6 * eccentricity / length_m
        q_left, q_right = average * (1 - factor), average * (1 + factor)
        start, end = 0.0, length_m
    else:
        peak = 2 * force / (width_m * contact)
        if eccentricity > 0:
            start, end, q_left, q_right = length_m - contact, length_m, 0.0, peak
        else:
            start, end, q_left, q_right = 0.0, contact, peak, 0.0

    def section(x):
        span = max(0.0, min(x, end) - start)
        slope = (q_right - q_left) / contact
        uplift = width_m * (q_left * span + slope * span**2 / 2)
        integral = width_m * (
            (x - start) * (q_left * span + slope * span**2 / 2)
            - q_left * span**2 / 2
            - slope * span**3 / 3
        )
        downward = [(p1_kn, x1_m), (p2_kn, x2_m)]
        weight_per_m = weight_kn / length_m
        return {
            "x_m": x,
            "shear_kN": uplift - weight_per_m * x - sum(p for p, loc in downward if loc <= x),
            "moment_kNm": integral
            - weight_per_m * x**2 / 2
            - sum(p * max(0.0, x - loc) for p, loc in downward),
        }

    pressure = max(q_left, q_right)
    return {
        "type": "Combined footing service screening",
        "status": "Service screening only",
        "checks": {
            "Gross pressure": "PASS" if pressure <= gross_allowable_kpa else "FAIL",
            "RCC design": "WITHHELD",
        },
        "loads": {
            "Total gross load kN": force,
            "Resultant X m": center + eccentricity,
            "Peak gross pressure kPa": pressure,
            "Contact length m": contact,
        },
        "pressure_profile": [[start, q_left], [end, q_right]],
        "section_samples": [section(x) for x in sorted({0.0, x1_m, x2_m, length_m})],
    }


def strap(
    spacing_m,
    exterior_offset_m,
    p1_kn,
    p2_kn,
    area1_m2,
    area2_m2,
    gross_allowable_kpa,
    weight1_kn=0,
    weight2_kn=0,
):
    positive(
        spacing_m=spacing_m,
        p1_kn=p1_kn,
        p2_kn=p2_kn,
        area1_m2=area1_m2,
        area2_m2=area2_m2,
        gross_allowable_kpa=gross_allowable_kpa,
    )
    if not all(isfinite(v) and v >= 0 for v in (exterior_offset_m, weight1_kn, weight2_kn)):
        raise ValueError("Use a nonnegative outward offset and nonnegative centered weights.")
    moment = p1_kn * exterior_offset_m
    transfer = moment / spacing_m
    left, right = p1_kn + weight1_kn + transfer, p2_kn + weight2_kn - transfer
    if right <= 0:
        return {
            "type": "Strap footing service screening",
            "status": "Service screening only",
            "checks": {
                "Soil contact": "FAIL",
                "Gross pressure": "WITHHELD",
                "RCC design": "WITHHELD",
            },
            "loads": {"Exterior reaction kN": left, "Interior reaction kN": right},
        }
    q1, q2 = left / area1_m2, right / area2_m2
    return {
        "type": "Strap footing service screening",
        "status": "Service screening only",
        "checks": {
            "Gross pressure": "PASS" if max(q1, q2) <= gross_allowable_kpa else "FAIL",
            "RCC design": "WITHHELD",
        },
        "loads": {
            "Exterior reaction kN": left,
            "Interior reaction kN": right,
            "Exterior gross pressure kPa": q1,
            "Interior gross pressure kPa": q2,
            "Idealized strap transfer kN": transfer,
            "Exterior load moment kNm": moment,
        },
    }
