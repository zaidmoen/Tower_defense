from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from .utils import clamp, mix
from .visuals import blit_glow


@dataclass
class HitRing:
    x: float
    y: float
    color: tuple[int, int, int]
    radius: float = 8
    growth: float = 120
    life: float = 0.18
    max_life: float = 0.18

    def update(self, dt: float) -> bool:
        self.radius += self.growth * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface) -> None:
        a = clamp(self.life / self.max_life, 0, 1)
        col = mix(self.color, (255, 255, 255), 1 - a)
        blit_glow(surf, self.x, self.y, int(self.radius * 0.7), self.color, int(35 * a))
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), int(self.radius), max(1, int(3 * a)))


@dataclass
class MuzzleFlash:
    x: float
    y: float
    angle: float
    color: tuple[int, int, int]
    life: float = 0.06
    max_life: float = 0.06
    size: float = 14

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface) -> None:
        a = clamp(self.life / self.max_life, 0, 1)
        nx, ny = math.cos(self.angle), math.sin(self.angle)
        px, py = -ny, nx
        cx, cy = int(self.x + nx * 28), int(self.y + ny * 28)
        s = int(self.size * (0.6 + a * 0.5))
        pts = [
            (int(cx + nx * s), int(cy + ny * s)),
            (int(cx - nx * s * 0.4 + px * s * 0.5), int(cy - ny * s * 0.4 + py * s * 0.5)),
            (int(cx - nx * s * 0.4 - px * s * 0.5), int(cy - ny * s * 0.4 - py * s * 0.5)),
        ]
        col = mix((255, 240, 200), self.color, 0.55)
        pygame.draw.polygon(surf, col, pts)
        blit_glow(surf, cx, cy, s, self.color, int(80 * a))
        pygame.draw.circle(surf, (255, 255, 255), (cx, cy), max(2, s // 3))


@dataclass
class WaveBanner:
    text: str
    subtext: str
    color: tuple[int, int, int]
    life: float = 2.4
    max_life: float = 2.4
    urgent: bool = False

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface, font_lg: pygame.font.Font, font_md: pygame.font.Font) -> None:
        t = clamp(self.life / self.max_life, 0, 1)
        slide = (1 - t) * 40
        alpha_t = min(1, t * 3) * min(1, self.life * 2)
        y = 72 + slide
        w = 520
        x = surf.get_width() // 2 - w // 2
        panel = pygame.Surface((w, 78), pygame.SRCALPHA)
        bg = (*mix((6, 12, 20), self.color, 0.12), int(210 * alpha_t))
        pygame.draw.rect(panel, bg, (0, 0, w, 78), border_radius=12)
        border = mix(self.color, (255, 255, 255), 0.2)
        pygame.draw.rect(panel, (*border, int(255 * alpha_t)), (0, 0, w, 78), 3, border_radius=12)
        if self.urgent:
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.012)
            pygame.draw.rect(panel, (*mix(self.color, (255, 80, 80), pulse), int(80 * alpha_t)), (0, 0, w, 6), border_radius=12)
        title_col = mix((180, 190, 200), self.color, alpha_t)
        title = font_lg.render(self.text, True, title_col)
        sub = font_md.render(self.subtext, True, mix((120, 140, 160), self.color, 0.7 * alpha_t))
        panel.blit(title, (w // 2 - title.get_width() // 2, 12))
        panel.blit(sub, (w // 2 - sub.get_width() // 2, 46))
        surf.blit(panel, (x, y))


@dataclass
class DangerZone:
    x: float
    y: float
    radius: float
    life: float
    max_life: float
    color: tuple[int, int, int] = (255, 70, 90)
    damage_accum: float = 0.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface) -> None:
        a = clamp(self.life / self.max_life, 0, 1)
        pulse = 0.85 + 0.15 * math.sin(pygame.time.get_ticks() * 0.018)
        r = int(self.radius * pulse)
        col = mix((40, 10, 18), self.color, 0.35 * a)
        blit_glow(surf, self.x, self.y, int(self.radius * pulse), self.color, int(30 * a))
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), r, 2)
        inner = int(r * 0.55)
        pygame.draw.circle(surf, mix((20, 5, 10), self.color, 0.25), (int(self.x), int(self.y)), inner, 1)