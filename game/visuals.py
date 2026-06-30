from __future__ import annotations

import math

import pygame

from .utils import clamp, mix

_GLOW_CACHE: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}


def glow_surface(radius: int, color: tuple[int, int, int], alpha: int = 70) -> pygame.Surface:
    key = (radius, color)
    if key in _GLOW_CACHE:
        return _GLOW_CACHE[key]
    size = radius * 2 + 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx, cy = radius + 1, radius + 1
    for r in range(radius, 0, -2):
        a = int(alpha * (r / radius) ** 1.6)
        pygame.draw.circle(surf, (*color, a), (cx, cy), r)
    _GLOW_CACHE[key] = surf
    return surf


def blit_glow(dest: pygame.Surface, x: float, y: float, radius: int, color: tuple[int, int, int], alpha: int = 70) -> None:
    g = glow_surface(radius, color, alpha)
    dest.blit(g, (int(x) - g.get_width() // 2, int(y) - g.get_height() // 2))


def draw_ring(dest: pygame.Surface, x: float, y: float, radius: int, color: tuple[int, int, int], width: int = 2) -> None:
    pygame.draw.circle(dest, color, (int(x), int(y)), radius, width)


def draw_hp_bar(
    surf: pygame.Surface,
    cx: int,
    cy: int,
    w: int,
    h: int,
    ratio: float,
    shield_ratio: float = 0,
) -> None:
    x = cx - w // 2
    y = cy
    pygame.draw.rect(surf, (4, 8, 14), (x - 2, y - 2, w + 4, h + 4), border_radius=4)
    pygame.draw.rect(surf, (12, 20, 32), (x, y, w, h), border_radius=3)
    ratio = clamp(ratio, 0, 1)
    if ratio > 0:
        hp_col = (80, 255, 140) if ratio > 0.35 else (255, 200, 70) if ratio > 0.15 else (255, 80, 100)
        inner_w = max(2, int((w - 2) * ratio))
        pygame.draw.rect(surf, hp_col, (x + 1, y + 1, inner_w, h - 2), border_radius=2)
        shine = mix(hp_col, (255, 255, 255), 0.35)
        pygame.draw.rect(surf, shine, (x + 1, y + 1, inner_w, max(1, (h - 2) // 3)), border_radius=2)
    if shield_ratio > 0:
        sw = int(w * clamp(shield_ratio, 0, 1))
        pygame.draw.rect(surf, (100, 180, 255), (x, y - 6, sw, 3), border_radius=2)


def make_vignette(w: int, h: int, strength: float = 0.55) -> pygame.Surface:
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    step = 6
    for y in range(0, h, step):
        for x in range(0, w, step):
            nx = abs(x - w / 2) / (w / 2)
            ny = abs(y - h / 2) / (h / 2)
            v = clamp((nx ** 1.4 + ny ** 1.2) * strength, 0, 1)
            if v > 0.02:
                pygame.draw.rect(surf, (0, 0, 0, int(v * 110)), (x, y, step, step))
    return surf.convert_alpha()


def make_scanlines(w: int, h: int, alpha: int = 18) -> pygame.Surface:
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(0, h, 3):
        pygame.draw.line(surf, (0, 0, 0, alpha), (0, y), (w, y))
    return surf.convert_alpha()


def draw_beam_glow(surf: pygame.Surface, a, b, color: tuple[int, int, int], life: float) -> None:
    a_int = (int(a[0]), int(a[1]))
    b_int = (int(b[0]), int(b[1]))
    glow = mix((8, 14, 24), color, 0.35)
    pygame.draw.line(surf, glow, a_int, b_int, 11)
    pygame.draw.line(surf, mix(color, (255, 255, 255), 0.15), a_int, b_int, 4)
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    blit_glow(surf, mid[0], mid[1], 10, color, int(40 * clamp(life / 0.1, 0, 1)))