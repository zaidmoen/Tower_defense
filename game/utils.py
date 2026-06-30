from __future__ import annotations

import math
import random
from typing import Iterable


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = clamp(t, 0, 1)
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


def dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def norm(dx: float, dy: float) -> tuple[float, float]:
    l = math.hypot(dx, dy)
    if l <= 0.00001:
        return 0.0, 0.0
    return dx / l, dy / l


def angle_to(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.atan2(b[1] - a[1], b[0] - a[0])


def point_segment_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    abx, aby = bx - ax, by - ay
    apx, apy = px - ax, py - ay
    ab2 = abx * abx + aby * aby
    if ab2 <= 0.00001:
        return math.hypot(px - ax, py - ay)
    t = clamp((apx * abx + apy * aby) / ab2, 0, 1)
    cx = ax + abx * t
    cy = ay + aby * t
    return math.hypot(px - cx, py - cy)


def distance_to_polyline(point: tuple[float, float], points: list[tuple[int, int]]) -> float:
    px, py = point
    return min(
        point_segment_distance(px, py, points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])
        for i in range(len(points) - 1)
    )


def polygon(cx: float, cy: float, r: float, sides: int, rotation: float = 0.0) -> list[tuple[int, int]]:
    return [
        (int(cx + math.cos(rotation + i * math.tau / sides) * r), int(cy + math.sin(rotation + i * math.tau / sides) * r))
        for i in range(sides)
    ]


def jitter(amount: float) -> float:
    return random.uniform(-amount, amount)