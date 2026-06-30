from __future__ import annotations

import math
import random

import pygame


class NeonOverkillRenderer:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.time = 0.0
        self.flash = 0.0
        self.chromatic_power = 0.0
        self.impact_power = 0.0

        self.fps_font = pygame.font.Font(None, 20)
        self._fog_particles = self._make_fog_particles(120)
        self._scanlines = self._make_scanlines()
        self._vignette = self._make_vignette()
        self._fog_surface = pygame.Surface((width, height), pygame.SRCALPHA)
        self._overlay = pygame.Surface((width, height), pygame.SRCALPHA)

    def _make_fog_particles(self, count: int) -> list[dict]:
        rng = random.Random(404)
        return [
            {
                "x": rng.uniform(-120, self.width + 120),
                "y": rng.uniform(-40, self.height + 40),
                "r": rng.uniform(45, 150),
                "speed": rng.uniform(5, 26),
                "alpha": rng.randint(8, 30),
                "phase": rng.uniform(0, math.tau),
            }
            for _ in range(count)
        ]

    def _make_scanlines(self) -> pygame.Surface:
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        for y in range(0, self.height, 4):
            pygame.draw.line(surf, (0, 0, 0, 30), (0, y), (self.width, y))
        for y in range(2, self.height, 10):
            pygame.draw.line(surf, (110, 210, 255, 8), (0, y), (self.width, y))
        return surf.convert_alpha()

    def _make_vignette(self) -> pygame.Surface:
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        cx, cy = self.width / 2, self.height / 2
        max_d = math.hypot(cx, cy)
        step = 6
        for y in range(0, self.height, step):
            for x in range(0, self.width, step):
                d = math.hypot(x - cx, y - cy) / max_d
                alpha = int(max(0.0, d - 0.25) * 210)
                if alpha > 0:
                    pygame.draw.rect(surf, (0, 0, 0, min(185, alpha)), (x, y, step, step))
        return surf.convert_alpha()

    def update(self, dt: float) -> None:
        self.time += dt
        self.flash = max(0.0, self.flash - dt * 2.8)
        self.chromatic_power = max(0.0, self.chromatic_power - dt * 4.8)
        self.impact_power = max(0.0, self.impact_power - dt * 3.8)
        for p in self._fog_particles:
            p["x"] += p["speed"] * dt
            p["y"] += math.sin(self.time * 0.55 + p["phase"]) * 9 * dt
            if p["x"] - p["r"] > self.width:
                p["x"] = -p["r"] - random.uniform(20, 140)
                p["y"] = random.uniform(-40, self.height + 40)

    def kick(self, power: float = 1.0) -> None:
        self.flash = min(1.0, self.flash + 0.24 * power)
        self.chromatic_power = min(1.0, self.chromatic_power + 0.35 * power)
        self.impact_power = min(1.0, self.impact_power + 0.45 * power)

    def small_kick(self) -> None:
        self.flash = min(0.32, self.flash + 0.026)
        self.chromatic_power = min(0.33, self.chromatic_power + 0.04)

    def _quality(self, settings: dict) -> str:
        q = str(settings.get("graphics_quality", "psycho")).lower()
        return q if q in {"low", "medium", "ultra", "psycho"} else "psycho"

    def _draw_fog(self, surf: pygame.Surface, quality: str) -> None:
        if quality == "low":
            intensity = 0.25
        elif quality == "medium":
            intensity = 0.45
        elif quality == "ultra":
            intensity = 0.72
        else:
            intensity = 1.0
        self._fog_surface.fill((0, 0, 0, 0))
        for p in self._fog_particles:
            alpha = int(p["alpha"] * intensity)
            if alpha <= 0:
                continue
            pulse = 0.5 + 0.5 * math.sin(self.time * 0.5 + p["phase"])
            color = (int(22 + 24 * pulse), int(78 + 58 * pulse), int(120 + 75 * pulse), alpha)
            pygame.draw.circle(self._fog_surface, color, (int(p["x"]), int(p["y"])), int(p["r"]))
        surf.blit(self._fog_surface, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _bloom(self, surf: pygame.Surface, quality: str) -> None:
        if quality == "low":
            return
        if quality == "medium":
            scale, alpha, extra = 4, 38, False
        elif quality == "ultra":
            scale, alpha, extra = 5, 56, True
        else:
            scale, alpha, extra = 6, 74, True
        small = pygame.transform.smoothscale(surf, (max(1, self.width // scale), max(1, self.height // scale)))
        bloom = pygame.transform.smoothscale(small, (self.width, self.height))
        bloom.set_alpha(alpha)
        surf.blit(bloom, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if extra:
            tiny = pygame.transform.smoothscale(surf, (max(1, self.width // 12), max(1, self.height // 12)))
            fat = pygame.transform.smoothscale(tiny, (self.width, self.height))
            fat.set_alpha(max(16, alpha // 2))
            surf.blit(fat, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _cinematic_grade(self, surf: pygame.Surface, quality: str) -> None:
        self._overlay.fill((4, 8, 18, 28 if quality != "low" else 12))
        surf.blit(self._overlay, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
        self._overlay.fill((8, 34, 58, 20 if quality != "low" else 8))
        surf.blit(self._overlay, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _flash_layer(self, surf: pygame.Surface, base_hp: int, max_base_hp: int, boss_alive: bool) -> None:
        if self.flash > 0.01:
            self._overlay.fill((100, 190, 255, int(86 * self.flash)))
            surf.blit(self._overlay, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        danger = 1.0 - max(0.0, min(1.0, base_hp / max(1, max_base_hp)))
        boss = 0.0
        red_power = max(danger * 0.62, boss)
        if red_power > 0.01:
            pulse = 0.55 + 0.45 * math.sin(self.time * 7.5)
            self._overlay.fill((255, 35, 80, int(55 * red_power * pulse)))
            surf.blit(self._overlay, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)

    def _chromatic(self, surf: pygame.Surface, quality: str) -> pygame.Surface:
        if quality == "low" or self.chromatic_power <= 0.01:
            return surf
        offset = int(2 + self.chromatic_power * 8)
        red = surf.copy()
        blue = surf.copy()
        red.fill((255, 50, 50, 100), special_flags=pygame.BLEND_RGBA_MULT)
        blue.fill((60, 150, 255, 100), special_flags=pygame.BLEND_RGBA_MULT)
        out = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        out.blit(red, (-offset, 0), special_flags=pygame.BLEND_RGBA_ADD)
        out.blit(blue, (offset, 0), special_flags=pygame.BLEND_RGBA_ADD)
        out.blit(surf, (0, 0))
        return out.convert_alpha()

    def _fps(self, screen: pygame.Surface, clock: pygame.time.Clock, x: int, y: int) -> None:
        fps = int(clock.get_fps())
        color = (120, 255, 210) if fps >= 50 else (255, 211, 115) if fps >= 35 else (255, 95, 115)
        text = self.fps_font.render(f"NEON FX  |  {fps} FPS", True, color)
        bg = pygame.Surface((text.get_width() + 18, text.get_height() + 9), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 150))
        screen.blit(bg, (x, y))
        screen.blit(text, (x + 9, y + 5))

    def render_world(
        self,
        screen: pygame.Surface,
        world: pygame.Surface,
        offset: tuple[int, int],
        clock: pygame.time.Clock,
        settings: dict,
        base_hp: int,
        max_base_hp: int,
        boss_alive: bool,
    ) -> None:
        quality = self._quality(settings)
        processed = world.copy()
        if settings.get("fog", True):
            self._draw_fog(processed, quality)
        self._cinematic_grade(processed, quality)
        if settings.get("bloom", True):
            self._bloom(processed, quality)
        self._flash_layer(processed, base_hp, max_base_hp, boss_alive)
        processed.blit(self._vignette, (0, 0))
        if quality in {"ultra", "psycho"}:
            processed.blit(self._scanlines, (0, 0))
        if settings.get("chromatic", True):
            processed = self._chromatic(processed, quality)
        screen.blit(processed, offset)
        if settings.get("show_fps", True):
            self._fps(screen, clock, 12, 10)