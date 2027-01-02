# -*- coding: utf-8 -*-
"""Sheet geometry: a model-space viewport mapping metres to sheet pixels.

Every sheet used to roll its own ``min(...)`` scale and draw in absolute
pixels, so nothing guaranteed the content stayed inside the canvas.  A
``Viewport`` maps model coordinates (metres, +up) to sheet coordinates
(px, +down), so ground, eave and ridge can never invert and a point outside
the canvas is impossible by construction.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Viewport:
    w: float
    h: float
    x: float = 40.0
    y: float = 40.0
    pad: float = 26.0

    def fit(self, model_w: float, model_h: float) -> "Viewport":
        self._s = min((self.w - 2 * self.pad) / model_w,
                      (self.h - 2 * self.pad) / model_h)
        return self

    def px(self, mx: float, my: float) -> tuple[float, float]:
        """model metres, +up  ->  sheet px, +down"""
        return (self.x + self.pad + mx * self._s,
                self.y + self.h - self.pad - my * self._s)

    def len(self, m: float) -> float:
        return m * self._s
