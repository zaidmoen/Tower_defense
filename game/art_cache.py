from __future__ import annotations

import math

import pygame

from .settings import FIELD_W, HEIGHT, PATH_POINTS, TOWERS, WEAPONS
from .utils import angle_to, clamp, mix, polygon
from .visuals import blit_glow, draw_hp_bar, draw_ring, glow_surface, make_scanlines, make_vignette


class ArtCache:
    """Pre-rendered sprites, glows, and UI chrome."""

    def __init__(self) -> None:
        self._tower_bases: dict[str, pygame.Surface] = {}
        self._tower_icons: dict[str, pygame.Surface] = {}
        self._card_rarity_glow: dict[str, pygame.Surface] = {}
        self._pad_surfaces: dict[str, pygame.Surface] = {}
        self.font_tower_lvl = pygame.font.Font(None, 16)
        self.font_ui_tag = pygame.font.Font(None, 20)
        self.font_card_rarity = pygame.font.Font(None, 22)
        self.jammed_label = self.font_ui_tag.render("JAMMED", True, (255, 100, 100))
        self.level_badges = {lvl: self.font_tower_lvl.render(str(lvl), True, (255, 255, 255)) for lvl in range(1, 6)}
        self.operator_shadow = self._make_shadow(48, 20)
        self.vignette = make_vignette(FIELD_W, HEIGHT)
        self.scanlines = make_scanlines(FIELD_W, HEIGHT, 14)
        self._build_tower_assets()
        self._build_card_glows()
        self._build_pad_surfaces()

    def _make_shadow(self, w: int, h: int) -> pygame.Surface:
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 90), (0, 0, w, h))
        return s.convert_alpha()

    def _build_pad_surfaces(self) -> None:
        for key, accent in (("idle", (70, 95, 118)), ("hover", (102, 185, 255)), ("occupied", (145, 190, 230))):
            s = pygame.Surface((52, 52), pygame.SRCALPHA)
            cx, cy = 26, 28
            pygame.draw.circle(s, (0, 0, 0, 60), (cx + 2, cy + 3), 22)
            pygame.draw.polygon(s, mix((20, 34, 50), accent, 0.15 if key != "occupied" else 0.3),
                              polygon(cx, cy, 22, 8, math.pi / 8))
            pygame.draw.polygon(s, accent, polygon(cx, cy, 22, 8, math.pi / 8), 2)
            pygame.draw.polygon(s, mix((30, 48, 66), accent, 0.2), polygon(cx, cy, 10, 4, math.pi / 4))
            self._pad_surfaces[key] = s.convert_alpha()

    def pad_surface(self, occupied: bool, highlight: bool) -> pygame.Surface:
        if occupied:
            return self._pad_surfaces["occupied"]
        return self._pad_surfaces["hover"] if highlight else self._pad_surfaces["idle"]

    def _build_tower_assets(self) -> None:
        for kind, data in TOWERS.items():
            color = data["color"]
            accent = data["accent"]
            base = pygame.Surface((64, 64), pygame.SRCALPHA)
            cx, cy = 32, 34
            pygame.draw.circle(base, (0, 0, 0, 70), (cx + 3, cy + 5), 26)
            pygame.draw.polygon(base, mix((14, 22, 34), color, 0.25), polygon(cx, cy, 26, 8, math.pi / 8))
            pygame.draw.polygon(base, mix((22, 36, 52), color, 0.4), polygon(cx, cy, 22, 8, math.pi / 8))
            pygame.draw.polygon(base, mix(color, (255, 255, 255), 0.1), polygon(cx, cy, 22, 8, math.pi / 8), 2)
            for i in range(8):
                ang = i * math.tau / 8
                lx = int(cx + math.cos(ang) * 20)
                ly = int(cy + math.sin(ang) * 20)
                pygame.draw.circle(base, accent, (lx, ly), 3)
            pygame.draw.circle(base, accent, (cx, cy - 12), 6)
            pygame.draw.circle(base, mix(accent, (255, 255, 255), 0.4), (cx, cy - 12), 3)
            self._tower_bases[kind] = base.convert_alpha()
            icon = pygame.Surface((40, 40), pygame.SRCALPHA)
            ix, iy = 20, 22
            if kind == "blaster":
                pygame.draw.rect(icon, color, (ix - 10, iy - 4, 20, 8), border_radius=3)
                pygame.draw.rect(icon, accent, (ix + 2, iy - 2, 14, 4), border_radius=2)
            elif kind == "sniper":
                pygame.draw.rect(icon, mix(color, (20, 40, 60), 0.3), (ix - 14, iy - 5, 28, 10), border_radius=2)
                pygame.draw.rect(icon, accent, (ix + 4, iy - 2, 18, 4))
            elif kind == "cryo":
                for a in range(6):
                    ang = a * math.tau / 6
                    pygame.draw.line(icon, accent, (ix, iy), (int(ix + math.cos(ang) * 14), int(iy + math.sin(ang) * 14)), 2)
            elif kind == "rocket":
                pygame.draw.polygon(icon, color, [(ix - 8, iy + 6), (ix, iy - 12), (ix + 8, iy + 6)])
            elif kind == "tesla":
                pygame.draw.circle(icon, accent, (ix, iy - 2), 9, 2)
            elif kind == "drone":
                pygame.draw.circle(icon, color, (ix, iy), 10)
                pygame.draw.circle(icon, accent, (ix, iy), 5)
                for side in (-1, 1):
                    pygame.draw.line(icon, accent, (ix, iy), (ix + side * 15, iy - 8), 2)
                    pygame.draw.circle(icon, accent, (ix + side * 15, iy - 8), 3)
            else:
                pygame.draw.rect(icon, color, (ix - 10, iy - 10, 20, 20), border_radius=4)
            self._tower_icons[kind] = icon.convert_alpha()

    def _build_card_glows(self) -> None:
        for rarity, col in (
            ("COMMON", (145, 172, 203)),
            ("RARE", (102, 185, 255)),
            ("EPIC", (201, 158, 255)),
            ("LEGENDARY", (255, 120, 165)),
            ("CURSED", (255, 211, 115)),
        ):
            glow = pygame.Surface((290, 230), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*mix(col, (255, 255, 255), 0.15), 50), (0, 0, 290, 230), border_radius=16)
            pygame.draw.rect(glow, (*col, 100), (0, 0, 290, 230), 3, border_radius=16)
            self._card_rarity_glow[rarity] = glow.convert_alpha()

    def tower_base(self, kind: str) -> pygame.Surface:
        return self._tower_bases[kind]

    def tower_icon(self, kind: str) -> pygame.Surface:
        return self._tower_icons[kind]

    def card_glow(self, rarity: str) -> pygame.Surface:
        return self._card_rarity_glow.get(rarity, self._card_rarity_glow["COMMON"])


def draw_operator(surf: pygame.Surface, x: float, y: float, angle: float, weapon: str,
                  move_anim: float, tick: int, hp_flash: float) -> None:
    art = get_art_lazy()
    cx, cy = int(x), int(y)
    nx, ny = math.cos(angle), math.sin(angle)
    px, py = -ny, nx
    accent = WEAPONS[weapon]["color"]
    bob = math.sin(move_anim * 15) * 2.0 if move_anim > 0.01 else 0
    cy = int(cy + bob)
    pulse = 0.5 + 0.5 * math.sin(tick * 0.009)

    surf.blit(art.operator_shadow, (cx - 24, cy + 10))
    blit_glow(surf, cx, cy, 26, mix(accent, (80, 160, 255), 0.45), int(34 + pulse * 14))

    stride = math.sin(move_anim * 16) * 7
    for side in (-1, 1):
        hip = (int(cx - nx * 5 + px * side * 8), int(cy - ny * 5 + py * side * 8))
        knee = (int(cx - nx * 14 + px * side * (10 + stride * 0.25)), int(cy - ny * 14 + py * side * (10 + stride * 0.25)))
        foot = (int(cx - nx * 23 + px * side * (11 + stride)), int(cy - ny * 23 + py * side * (11 + stride)))
        pygame.draw.line(surf, (20, 32, 46), hip, knee, 7)
        pygame.draw.line(surf, (58, 96, 132), hip, knee, 3)
        pygame.draw.line(surf, (18, 28, 40), knee, foot, 7)
        pygame.draw.line(surf, mix((65, 105, 145), accent, 0.25), knee, foot, 3)
        pygame.draw.circle(surf, (8, 15, 25), foot, 6)
        pygame.draw.circle(surf, accent, foot, 6, 1)

    body_dark = mix((22, 38, 58), accent, 0.10)
    body_mid = mix((48, 88, 128), accent, 0.20)
    body_light = mix(body_mid, (235, 250, 255), 0.22)
    if hp_flash > 0:
        body_mid = mix(body_mid, (255, 80, 80), 0.45 * hp_flash / 0.15)
        body_light = mix(body_light, (255, 120, 120), 0.45 * hp_flash / 0.15)

    torso = [(int(cx + nx * 13), int(cy + ny * 13)),
             (int(cx + px * 16 - nx * 2), int(cy + py * 16 - ny * 2)),
             (int(cx - nx * 17), int(cy - ny * 17)),
             (int(cx - px * 16 - nx * 2), int(cy - py * 16 - ny * 2))]
    pygame.draw.polygon(surf, (5, 10, 18), [(a + 2, b + 3) for a, b in torso])
    pygame.draw.polygon(surf, body_dark, torso)
    inner = [(int(cx + nx * 9), int(cy + ny * 9)),
             (int(cx + px * 11 - nx * 2), int(cy + py * 11 - ny * 2)),
             (int(cx - nx * 12), int(cy - ny * 12)),
             (int(cx - px * 11 - nx * 2), int(cy - py * 11 - ny * 2))]
    pygame.draw.polygon(surf, body_mid, inner)
    pygame.draw.line(surf, body_light, inner[1], inner[2], 2)
    pygame.draw.line(surf, accent, (int(cx - nx * 2 - px * 7), int(cy - ny * 2 - py * 7)),
                     (int(cx + nx * 8 - px * 5), int(cy + ny * 8 - py * 5)), 2)

    for side in (-1, 1):
        sx, sy = int(cx + px * side * 17 + nx * 2), int(cy + py * side * 17 + ny * 2)
        pygame.draw.circle(surf, (6, 12, 22), (sx + 1, sy + 2), 10)
        pygame.draw.circle(surf, mix(body_mid, (210, 235, 255), 0.12), (sx, sy), 9)
        pygame.draw.circle(surf, accent, (sx, sy), 9, 2)
    core = (int(cx + nx * 5), int(cy + ny * 5))
    pygame.draw.circle(surf, (8, 16, 26), core, 6)
    pygame.draw.circle(surf, accent, core, 5, 2)
    blit_glow(surf, core[0], core[1], 7, accent, 35)

    head = (int(cx - nx * 11), int(cy - ny * 11))
    pygame.draw.circle(surf, (4, 9, 17), (head[0] + 2, head[1] + 3), 17)
    pygame.draw.circle(surf, mix((28, 56, 82), accent, 0.12), head, 16)
    pygame.draw.circle(surf, mix((55, 100, 140), accent, 0.20), head, 12)
    visor_tip = (int(head[0] + nx * 11), int(head[1] + ny * 11))
    visor_left = (int(head[0] + px * 8 + nx * 1), int(head[1] + py * 8 + ny * 1))
    visor_right = (int(head[0] - px * 8 + nx * 1), int(head[1] - py * 8 + ny * 1))
    pygame.draw.polygon(surf, (10, 20, 30), [visor_left, visor_tip, visor_right])
    pygame.draw.line(surf, accent, visor_left, visor_tip, 3)
    pygame.draw.line(surf, mix(accent, (255, 255, 255), 0.55), visor_tip, visor_right, 2)
    blit_glow(surf, visor_tip[0], visor_tip[1], 5, accent, 35)

    grip = (int(cx + nx * 9), int(cy + ny * 9))
    muzzle = (int(cx + nx * 44), int(cy + ny * 44))
    hand = (int(cx + nx * 16 - px * 8), int(cy + ny * 16 - py * 8))
    pygame.draw.line(surf, mix(body_dark, accent, 0.12), (int(cx - px * 12), int(cy - py * 12)), hand, 5)
    pygame.draw.circle(surf, accent, hand, 4)
    if weapon == "rifle":
        pygame.draw.line(surf, (38, 45, 56), grip, (int(cx + nx * 26), int(cy + ny * 26)), 8)
        pygame.draw.line(surf, (185, 200, 215), (int(cx + nx * 18), int(cy + ny * 18)), muzzle, 6)
        pygame.draw.line(surf, accent, (int(cx + nx * 30), int(cy + ny * 30)), muzzle, 3)
        pygame.draw.circle(surf, (255, 255, 255), muzzle, 3)
    elif weapon == "venom":
        pygame.draw.line(surf, (28, 70, 36), grip, (int(cx + nx * 26), int(cy + ny * 26)), 9)
        tank = (int(cx + nx * 18 + px * 8), int(cy + ny * 18 + py * 8))
        pygame.draw.circle(surf, (40, 115, 45), tank, 10)
        pygame.draw.circle(surf, accent, tank, 7, 2)
        pygame.draw.circle(surf, accent, muzzle, 6)
    elif weapon == "railgun":
        rear = (int(cx - nx * 3), int(cy - ny * 3))
        coil_a = (int(cx + nx * 18), int(cy + ny * 18))
        pygame.draw.line(surf, (30, 54, 68), rear, muzzle, 10)
        pygame.draw.line(surf, (165, 230, 255), coil_a, muzzle, 5)
        for offset in (-8, -2, 4, 10):
            ring = (int(cx + nx * (18 + offset)), int(cy + ny * (18 + offset)))
            pygame.draw.line(surf, accent, (int(ring[0] + px * 6), int(ring[1] + py * 6)),
                             (int(ring[0] - px * 6), int(ring[1] - py * 6)), 2)
        blit_glow(surf, muzzle[0], muzzle[1], 11, accent, 70)
    else:
        pygame.draw.line(surf, (70, 48, 58), grip, (int(cx + nx * 18), int(cy + ny * 18)), 9)
        rect = pygame.Rect(int(cx + nx * 14 - px * 8), int(cy + ny * 14 - py * 8), 30, 14)
        pygame.draw.rect(surf, mix((85, 58, 74), accent, 0.36), rect, border_radius=4)
        pygame.draw.line(surf, accent, (int(cx + nx * 30), int(cy + ny * 30)), muzzle, 6)
    blit_glow(surf, muzzle[0], muzzle[1], 8, accent, 48)


def draw_tower_turret(surf: pygame.Surface, kind: str, cx: int, cy: int, angle: float,
                      level: int, tick: int, selected: bool) -> None:
    data = TOWERS[kind]
    color, accent = data["color"], data["accent"]
    nx, ny = math.cos(angle), math.sin(angle)
    px, py = -ny, nx
    lvl = 1 + (level - 1) * 0.1

    if selected:
        pulse = 0.65 + 0.35 * math.sin(tick * 0.009)
        blit_glow(surf, cx, cy, int(32 + level * 2), accent, int(45 * pulse))
        draw_ring(surf, cx, cy, int(30 + level * 2), mix(accent, (255, 255, 255), 0.3), 2)

    if kind == "blaster":
        pygame.draw.circle(surf, mix(color, (30, 20, 15), 0.35), (cx, cy), int(11 * lvl))
        for side in (-1, 1):
            bx, by = int(cx + px * 7 * side), int(cy + py * 7 * side)
            ex, ey = int(bx + nx * 26 * lvl), int(by + ny * 26 * lvl)
            pygame.draw.line(surf, (60, 65, 75), (bx, by), (ex, ey), 7)
            pygame.draw.line(surf, (210, 215, 225), (bx, by), (ex, ey), 4)
            blit_glow(surf, ex, ey, 5, accent, 55)
    elif kind == "sniper":
        pygame.draw.rect(surf, mix(color, (15, 30, 50), 0.3), (cx - 10, cy - 10, 20, 20), border_radius=4)
        barrel = (int(cx + nx * 40 * lvl), int(cy + ny * 40 * lvl))
        pygame.draw.line(surf, (50, 60, 75), (cx, cy), barrel, 8)
        pygame.draw.line(surf, (210, 230, 250), (cx, cy), barrel, 5)
        blit_glow(surf, barrel[0], barrel[1], 7, accent, 60)
    elif kind == "cryo":
        rr = int(16 * lvl)
        for i in range(6):
            a = angle + i * math.tau / 6 + tick * 0.0025
            ex, ey = int(cx + math.cos(a) * rr), int(cy + math.sin(a) * rr)
            pygame.draw.line(surf, mix(accent, (255, 255, 255), 0.2), (cx, cy), (ex, ey), 3)
        pygame.draw.circle(surf, (180, 255, 252), (cx, cy), int(9 * lvl))
        blit_glow(surf, cx, cy, 12, accent, 40)
    elif kind == "rocket":
        pod = int(14 * lvl)
        pygame.draw.rect(surf, mix(color, (40, 20, 10), 0.2), (cx - pod, cy - pod // 2, pod * 2, pod), border_radius=5)
        for side in (-1, 1):
            tip = (int(cx + px * 9 * side + nx * 22), int(cy + py * 9 * side + ny * 22))
            pygame.draw.polygon(surf, accent, [tip,
                (int(tip[0] - nx * 12 + px * side * 7), int(tip[1] - ny * 12 + py * side * 7)),
                (int(tip[0] - nx * 12 - px * side * 7), int(tip[1] - ny * 12 - py * side * 7))])
            blit_glow(surf, tip[0], tip[1], 6, (255, 120, 60), 50)
    elif kind == "tesla":
        pygame.draw.rect(surf, mix(color, (25, 10, 45), 0.45), (cx - 6, cy + 2, 12, 16), border_radius=2)
        orb_y = cy - 8
        pygame.draw.circle(surf, accent, (cx, orb_y), int(11 * lvl), 3)
        t = tick * 0.008
        for i in range(3):
            a = t + i * 2.1
            pygame.draw.arc(surf, accent, (cx - 20, orb_y - 18, 40, 36), a, a + 1.4, 3)
        blit_glow(surf, cx, orb_y, 14, accent, 45)
    elif kind == "drone":
        hub_y = cy - 4
        pygame.draw.circle(surf, mix(color, (10, 35, 18), 0.35), (cx, hub_y), int(12 * lvl))
        pygame.draw.circle(surf, accent, (cx, hub_y), int(7 * lvl), 2)
        t = tick * 0.005
        for i in range(3):
            a = t + i * math.tau / 3
            dx, dy = int(math.cos(a) * 24 * lvl), int(math.sin(a) * 15 * lvl)
            px2, py2 = cx + dx, hub_y + dy
            pygame.draw.line(surf, mix(color, accent, 0.5), (cx, hub_y), (px2, py2), 2)
            pygame.draw.circle(surf, color, (px2, py2), 5)
            pygame.draw.circle(surf, accent, (px2, py2), 5, 1)
        emit = (int(cx + nx * 28 * lvl), int(hub_y + ny * 28 * lvl))
        blit_glow(surf, emit[0], emit[1], 8, accent, 55)
    else:
        pygame.draw.rect(surf, mix(color, (20, 5, 15), 0.25), (cx - 13, cy - 13, 26, 26), border_radius=6)
        pygame.draw.circle(surf, accent, (cx, cy), 10)
        emit = (int(cx + nx * 32 * lvl), int(cy + ny * 32 * lvl))
        pygame.draw.line(surf, (255, 255, 255), (cx, cy), emit, 5)
        blit_glow(surf, emit[0], emit[1], 8, accent, 65)


def draw_tower_level_badge(surf: pygame.Surface, cx: int, cy: int, level: int, art: ArtCache) -> None:
    bx, by = cx + 18, cy - 18
    pygame.draw.circle(surf, (6, 10, 18), (bx + 1, by + 1), 10)
    pygame.draw.circle(surf, (10, 18, 30), (bx, by), 10)
    pygame.draw.circle(surf, (102, 185, 255), (bx, by), 10, 2)
    img = art.level_badges.get(level, art.font_tower_lvl.render(str(level), True, (255, 255, 255)))
    surf.blit(img, (bx - img.get_width() // 2, by - img.get_height() // 2))


def draw_enemy_sprite(
    surf: pygame.Surface,
    kind: str,
    x: float,
    y: float,
    radius: float,
    color: tuple[int, int, int],
    body: tuple[int, int, int],
    path_index: int,
    tick: int,
    elite: bool,
    boss_variant: str,
    enraged: bool,
    font_small: pygame.font.Font,
) -> tuple[int, int]:
    cx, cy = int(x), int(y)
    shadow = glow_surface(max(8, int(radius)), (0, 0, 0), 45)
    surf.blit(shadow, (cx - shadow.get_width() // 2, cy + int(radius * 0.5) - 4))

    if kind == "runner":
        ang = angle_to((x, y), PATH_POINTS[min(path_index, len(PATH_POINTS) - 1)])
        pts = polygon(x, y, radius + 4, 3, ang)
        pygame.draw.polygon(surf, mix(body, (0, 0, 0), 0.25), [(p[0] + 2, p[1] + 2) for p in pts])
        pygame.draw.polygon(surf, body, pts)
        pygame.draw.polygon(surf, mix(body, (255, 255, 255), 0.25), pts, 1)
    elif kind == "brute":
        pts = polygon(x, y, radius + 5, 8, math.pi / 8)
        pygame.draw.polygon(surf, mix(body, (0, 0, 0), 0.3), [(p[0] + 3, p[1] + 3) for p in pts])
        pygame.draw.polygon(surf, body, pts)
        pygame.draw.circle(surf, (35, 45, 58), (cx, cy), int(radius * 0.55), 4)
    elif kind == "shield":
        blit_glow(surf, cx, cy, int(radius + 10), (120, 180, 255), 30)
        pygame.draw.circle(surf, body, (cx, cy), int(radius))
        pygame.draw.circle(surf, (160, 210, 255), (cx, cy), int(radius + 9), 3)
    elif kind == "splitter":
        rot = tick * 0.004
        pts = polygon(x, y, radius + 5, 5, rot)
        pygame.draw.polygon(surf, body, pts)
        pygame.draw.line(surf, (255, 255, 255), (cx - 5, cy), (cx + 5, cy), 2)
        pygame.draw.line(surf, (255, 255, 255), (cx, cy - 5), (cx, cy + 5), 2)
    elif kind == "armored":
        pts = polygon(x, y, radius + 4, 6, math.pi / 6)
        pygame.draw.polygon(surf, (45, 55, 68), pts, 4)
        pygame.draw.polygon(surf, body, polygon(x, y, radius + 1, 6, math.pi / 6))
    elif kind == "healer":
        blit_glow(surf, cx, cy, int(radius + 8), (100, 255, 160), 35)
        pygame.draw.circle(surf, body, (cx, cy), int(radius))
        for a in range(4):
            ang = a * math.pi / 2 + tick * 0.003
            hx, hy = int(cx + math.cos(ang) * (radius + 8)), int(cy + math.sin(ang) * (radius + 8))
            pygame.draw.line(surf, (140, 255, 190), (cx, cy), (hx, hy), 2)
        pygame.draw.circle(surf, (220, 255, 240), (cx, cy), 5)
    elif kind == "swarm":
        ang = angle_to((x, y), PATH_POINTS[min(path_index, len(PATH_POINTS) - 1)])
        pygame.draw.polygon(surf, body, polygon(x, y, radius + 2, 3, ang))
    elif kind == "phase":
        pulse = 0.45 + 0.55 * math.sin(tick * 0.011 + path_index * 0.37)
        ghost = mix(body, (125, 220, 255), 0.45)
        blit_glow(surf, cx, cy, int(radius + 12), ghost, int(18 + 26 * pulse))
        pygame.draw.circle(surf, mix((8, 14, 24), ghost, 0.32), (cx, cy), int(radius + 4), 2)
        pygame.draw.polygon(surf, body, polygon(x, y, radius + 4, 4, tick * 0.003))
        pygame.draw.circle(surf, mix(ghost, (255, 255, 255), 0.4), (cx, cy), max(3, int(radius * 0.34)))
    elif kind == "boss":
        variant_col = {"bulwark": (100, 160, 255), "brood": (180, 100, 255),
                     "nullifier": (255, 180, 80), "omega": (255, 50, 100)}.get(boss_variant, (255, 80, 120))
        if enraged:
            body = mix(body, (255, 60, 60), 0.35)
        blit_glow(surf, cx, cy, int(radius + 16), variant_col, 50)
        pygame.draw.circle(surf, (30, 5, 12), (cx + 6, cy + 8), int(radius + 8))
        pygame.draw.polygon(surf, body, polygon(x, y, radius + 10, 8, tick * 0.0015))
        pygame.draw.circle(surf, variant_col, (cx, cy), int(radius * 0.5))
        pygame.draw.circle(surf, mix(variant_col, (255, 255, 255), 0.3), (cx, cy), int(radius * 0.28))
        tag = boss_variant.upper()[:6] if boss_variant else "BOSS"
        label = font_small.render(tag, True, variant_col)
        surf.blit(label, (cx - label.get_width() // 2, cy - int(radius) - 38))
    elif kind == "airborne":
        # شكل خاص للطائرة
        pts = polygon(x, y, radius + 4, 4, tick * 0.005)
        pygame.draw.polygon(surf, body, pts)
        pygame.draw.line(surf, mix(body, (255, 255, 255), 0.5), (cx - radius, cy), (cx + radius, cy), 2)
        pygame.draw.line(surf, mix(body, (255, 255, 255), 0.5), (cx, cy - radius), (cx, cy + radius), 2)
    elif kind == "berserker":
        # شكل غاضب
        pts = polygon(x, y, radius + 4, 5, tick * 0.004)
        pygame.draw.polygon(surf, mix(body, (255, 0, 0), 0.2), pts)
        pygame.draw.polygon(surf, body, pts, 2)
        blit_glow(surf, cx, cy, int(radius + 6), (255, 80, 80), 40)
    elif kind == "shielder":
        # درع حوله
        blit_glow(surf, cx, cy, int(radius + 10), (0, 200, 255), 40)
        pygame.draw.circle(surf, body, (cx, cy), int(radius))
        pygame.draw.circle(surf, (0, 200, 255), (cx, cy), int(radius + 8), 2)
    else:
        pygame.draw.circle(surf, mix(body, (0, 0, 0), 0.25), (cx + 2, cy + 2), int(radius))
        pygame.draw.circle(surf, body, (cx, cy), int(radius))
        pygame.draw.circle(surf, mix(body, (255, 255, 255), 0.3), (cx - 4, cy - 4), max(2, int(radius * 0.35)))

    if elite:
        draw_ring(surf, cx, cy, int(radius + 12), (255, 215, 80), 2)
        crown_y = cy - int(radius) - 16
        pygame.draw.polygon(surf, (255, 220, 100), [(cx, crown_y - 8), (cx - 9, crown_y + 2), (cx + 9, crown_y + 2)])
        blit_glow(surf, cx, crown_y, 6, (255, 220, 100), 45)

    return cx, cy


_ART_SINGLETON: ArtCache | None = None


def get_art_lazy() -> ArtCache:
    global _ART_SINGLETON
    if _ART_SINGLETON is None:
        _ART_SINGLETON = ArtCache()
    return _ART_SINGLETON