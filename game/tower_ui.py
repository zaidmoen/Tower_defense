"""Tower cross-path selection UI panel for Sentinel Route Reborn."""
from __future__ import annotations

import math

import pygame

from .settings import COLORS, FIELD_W, HEIGHT, TOWER_PATHS, TOWERS
from .utils import mix
from .visuals import blit_glow


def draw_crosspath_panel(
    surf: pygame.Surface,
    tower_kind: str,
    tower_level: int,
    mouse: tuple[int, int],
    font_lg: pygame.font.Font,
    font_md: pygame.font.Font,
    font_sm: pygame.font.Font,
) -> tuple[pygame.Rect, pygame.Rect]:
    paths = TOWER_PATHS.get(tower_kind, {})
    path_a = paths.get("A", {"name": "Path A", "desc": "—"})
    path_b = paths.get("B", {"name": "Path B", "desc": "—"})
    tower_data = TOWERS.get(tower_kind, {})
    accent = tower_data.get("accent", COLORS["blue"])

    overlay = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
    overlay.fill((3, 7, 14, 210))
    surf.blit(overlay, (0, 0))

    panel_w, panel_h = 680, 310
    px = FIELD_W // 2 - panel_w // 2
    py = HEIGHT // 2 - panel_h // 2

    tick = pygame.time.get_ticks()
    _draw_hex_bg(surf, px, py, panel_w, panel_h, accent)

    pygame.draw.rect(surf, mix(COLORS["panel2"], accent, 0.12),
                     (px, py, panel_w, panel_h), border_radius=16)
    pygame.draw.rect(surf, accent, (px, py, panel_w, panel_h), 3, border_radius=16)
    pygame.draw.rect(surf, accent, (px, py, panel_w, 8), border_radius=16)

    scan_y = py + (tick / 18.0) % panel_h
    scan_surf = pygame.Surface((panel_w, 5), pygame.SRCALPHA)
    scan_surf.fill((*mix(accent, (255, 255, 255), 0.3), 40))
    surf.blit(scan_surf, (px, int(scan_y)))

    branch_num = "3rd" if tower_level == 3 else "5th"
    title = font_lg.render(f"SPECIALISE — {branch_num.upper()} UPGRADE", True, COLORS["text"])
    sub = font_md.render(f"{tower_data.get('name', tower_kind).upper()}  ·  Choose one path", True,
                         mix(COLORS["muted"], accent, 0.5))
    surf.blit(title, (FIELD_W // 2 - title.get_width() // 2, py + 18))
    surf.blit(sub, (FIELD_W // 2 - sub.get_width() // 2, py + 56))

    btn_w, btn_h = 280, 180
    gap = 32
    ax = px + (panel_w - btn_w * 2 - gap) // 2
    bx = ax + btn_w + gap
    by = py + 96

    rect_a = pygame.Rect(ax, by, btn_w, btn_h)
    rect_b = pygame.Rect(bx, by, btn_w, btn_h)

    hover_a = rect_a.collidepoint(mouse)
    hover_b = rect_b.collidepoint(mouse)

    _draw_choice_btn(surf, rect_a, "A", path_a["name"], path_a["desc"],
                     accent, hover_a, font_md, font_sm)
    _draw_choice_btn(surf, rect_b, "B", path_b["name"], path_b["desc"],
                     (200, 140, 255), hover_b, font_md, font_sm)

    hint = font_sm.render("Press [A] for Path A  |  Press [B] for Path B  |  ESC to cancel", True,
                           COLORS["muted"])
    surf.blit(hint, (FIELD_W // 2 - hint.get_width() // 2, py + panel_h - 30))

    return rect_a, rect_b


def draw_tower_tooltip(
    surf: pygame.Surface,
    tower_kind: str,
    tower_level: int,
    path_a: int,
    path_b: int,
    spec_name: str,
    mouse: tuple[int, int],
    font_sm: pygame.font.Font,
) -> None:
    from .settings import TOWERS
    data = TOWERS.get(tower_kind, {})
    lines = [
        f"{data.get('name', tower_kind)}  Lv {tower_level}",
        f"Role: {data.get('role', '—')}",
    ]
    if spec_name:
        lines.append(f"Path: {spec_name}")
        lines.append(f"A:{path_a}  B:{path_b}")

    accent = data.get("accent", COLORS["blue"])
    tw = max(font_sm.size(l)[0] for l in lines) + 20
    th = len(lines) * 18 + 12
    mx, my = mouse
    tx = min(mx + 14, FIELD_W - tw - 4)
    ty = max(my - th - 8, 4)
    pygame.draw.rect(surf, (6, 12, 22), (tx, ty, tw, th), border_radius=7)
    pygame.draw.rect(surf, accent, (tx, ty, tw, th), 1, border_radius=7)
    for i, line in enumerate(lines):
        col = COLORS["text"] if i == 0 else COLORS["muted"]
        img = font_sm.render(line, True, col)
        surf.blit(img, (tx + 10, ty + 6 + i * 18))


def draw_enemy_tooltip(
    surf: pygame.Surface,
    enemy_kind: str,
    enemy_hp: float,
    enemy_max_hp: float,
    properties: set,
    mouse: tuple[int, int],
    font_sm: pygame.font.Font,
) -> None:
    prop_str = "  ".join(sorted(properties)) if properties else "None"
    lines = [
        f"{enemy_kind.upper()}  HP {int(enemy_hp)}/{int(enemy_max_hp)}",
        f"Properties: {prop_str}",
    ]
    tw = max(font_sm.size(l)[0] for l in lines) + 20
    th = len(lines) * 18 + 12
    mx, my = mouse
    tx = min(mx + 14, FIELD_W - tw - 4)
    ty = max(my - th - 8, 4)
    pygame.draw.rect(surf, (14, 6, 22), (tx, ty, tw, th), border_radius=7)
    pygame.draw.rect(surf, COLORS["purple"], (tx, ty, tw, th), 1, border_radius=7)
    for i, line in enumerate(lines):
        col = COLORS["text"] if i == 0 else COLORS["muted"]
        img = font_sm.render(line, True, col)
        surf.blit(img, (tx + 10, ty + 6 + i * 18))


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _draw_hex_bg(surf: pygame.Surface, px: int, py: int, pw: int, ph: int,
                 accent: tuple[int, int, int]) -> None:
    surf.set_clip(pygame.Rect(px, py, pw, ph))
    hs = 14
    for hx in range(px - 20, px + pw + 20, int(hs * 1.732)):
        for hy in range(py - 20, py + ph + 20, int(hs * 1.5)):
            ox = int(hs * 1.732 / 2) if (hy // int(hs * 1.5)) % 2 != 0 else 0
            cx, cy = hx + ox, hy
            pts = [
                (cx, cy - hs),
                (cx + int(hs * 0.866), cy - hs // 2),
                (cx + int(hs * 0.866), cy + hs // 2),
                (cx, cy + hs),
                (cx - int(hs * 0.866), cy + hs // 2),
                (cx - int(hs * 0.866), cy - hs // 2),
            ]
            pygame.draw.polygon(surf, (*mix((8, 16, 28), accent, 0.08), 1), pts, 1)
    surf.set_clip(None)


def _draw_choice_btn(surf: pygame.Surface, rect: pygame.Rect, key: str,
                     name: str, desc: str, accent: tuple[int, int, int],
                     hover: bool, font_md: pygame.font.Font,
                     font_sm: pygame.font.Font) -> None:
    lift = 6 if hover else 0
    r = rect.move(0, -lift)
    pygame.draw.rect(surf, (2, 4, 8), r.move(5, 8), border_radius=12)
    fill = mix(COLORS["panel2"], accent, 0.18 if hover else 0.08)
    pygame.draw.rect(surf, fill, r, border_radius=12)
    border_w = 3 if hover else 2
    pygame.draw.rect(surf, accent, r, border_w, border_radius=12)
    if hover:
        blit_glow(surf, r.centerx, r.centery, 60, accent, 30)

    bx, by_ = r.x + 22, r.y + 22
    pygame.draw.circle(surf, mix(COLORS["panel"], accent, 0.35), (bx, by_), 18)
    pygame.draw.circle(surf, accent, (bx, by_), 18, 2)
    key_img = font_md.render(key, True, accent)
    surf.blit(key_img, (bx - key_img.get_width() // 2, by_ - key_img.get_height() // 2))

    name_img = font_md.render(name, True, COLORS["text"])
    surf.blit(name_img, (r.x + 50, r.y + 14))

    pygame.draw.line(surf, mix(accent, (60, 80, 100), 0.5),
                     (r.x + 14, r.y + 52), (r.right - 14, r.y + 52), 1)

    words = desc.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 > 28:
            lines.append(cur)
            cur = w
        else:
            cur = w if not cur else cur + " " + w
    if cur:
        lines.append(cur)
    for i, line in enumerate(lines[:4]):
        img = font_sm.render(line, True, COLORS["muted"])
        surf.blit(img, (r.x + 14, r.y + 64 + i * 20))

    hint = font_sm.render(f"[{key}] Select", True, mix(accent, COLORS["muted"], 0.5))
    surf.blit(hint, (r.x + r.w // 2 - hint.get_width() // 2, r.bottom - 24))