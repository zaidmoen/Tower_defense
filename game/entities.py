"""Core entity definitions for Sentinel Route Reborn."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from .art_cache import draw_enemy_sprite, draw_operator, draw_tower_level_badge, draw_tower_turret, get_art_lazy as get_art
from .settings import FIELD_W, HEIGHT, PATH_POINTS, TOWERS, TOWER_PATHS, WEAPONS
from .utils import angle_to, clamp, dist, mix, norm
from .visuals import blit_glow, draw_hp_bar

# ---------------------------------------------------------------------------
# Visual FX entities (keep as dataclasses for simplicity)
# ---------------------------------------------------------------------------

@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.75
    max_life: float = 0.75
    vy: float = -44

    def update(self, dt: float) -> bool:
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface, font: pygame.font.Font) -> None:
        alpha = clamp(self.life / self.max_life, 0, 1)
        color = mix((40, 45, 55), self.color, alpha)
        px = int(self.x - font.size(self.text)[0] / 2)
        py = int(self.y - font.size(self.text)[1] / 2)
        shadow = font.render(self.text, True, (10, 14, 22))
        img = font.render(self.text, True, color)
        surf.blit(shadow, (px + 1, py + 1))
        surf.blit(img, (px, py))


@dataclass
class DamageNumber:
    x: float
    y: float
    value: int
    color: tuple[int, int, int]
    life: float = 0.70
    max_life: float = 0.70
    vy: float = -58
    scale: float = 1.0

    def update(self, dt: float) -> bool:
        self.y += self.vy * dt
        self.vy *= (1 - dt * 3)
        self.life -= dt
        self.scale = 0.6 + 0.4 * clamp(self.life / self.max_life, 0, 1)
        return self.life > 0

    def draw(self, surf: pygame.Surface, font_sm: pygame.font.Font,
             font_md: pygame.font.Font) -> None:
        alpha = clamp(self.life / self.max_life, 0, 1)
        font = font_md if self.value >= 20 else font_sm
        label = str(self.value)
        col = mix((40, 45, 55), self.color, alpha)
        tw, th = font.size(label)
        px = int(self.x - tw * self.scale / 2)
        py = int(self.y - th * self.scale / 2)
        blit_glow(surf, self.x, self.y, int(tw * 0.6), self.color, int(45 * alpha))
        shadow = font.render(label, True, (8, 12, 22))
        img = font.render(label, True, col)
        surf.blit(shadow, (px + 1, py + 1))
        surf.blit(img, (px, py))


def spawn_damage_number(value: int, x: float, y: float,
                        color: tuple[int, int, int]) -> DamageNumber:
    jx = x + random.uniform(-8, 8)
    jy = y + random.uniform(-4, 4)
    speed = -68 if value >= 40 else -55
    life = 0.85 if value >= 40 else 0.70
    return DamageNumber(jx, jy, value, color, life=life, max_life=life, vy=speed)


@dataclass(eq=False)
class Particle(pygame.sprite.Sprite):
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    radius: float
    life: float
    drag: float = 0.94
    kind: str = "dot"
    gravity: float = 0.0

    def __post_init__(self):
        super().__init__()

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.vx *= self.drag
        self.vy *= self.drag
        shrink = 8.0 if self.kind == "chunk" else 6.5
        self.radius = max(0.5, self.radius - dt * shrink)
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface) -> None:
        if self.life <= 0:
            return
        ix, iy = int(self.x), int(self.y)
        a = clamp(self.life / 0.75, 0, 1)
        if self.kind == "chunk":
            r = max(1, int(self.radius))
            pygame.draw.rect(surf, self.color, (ix - r, iy - r, r * 2, r * 2))
        elif self.kind == "spark":
            col = mix(self.color, (255, 255, 255), 0.3)
            pygame.draw.line(surf, col, (ix, iy),
                             (int(self.x - self.vx * 0.05), int(self.y - self.vy * 0.05)), max(2, int(self.radius * 2)))
            blit_glow(surf, self.x, self.y, 4, self.color, int(50 * a))
        else:
            blit_glow(surf, self.x, self.y, max(3, int(self.radius * 2)), self.color, int(35 * a))
            pygame.draw.circle(surf, mix(self.color, (255, 255, 255), 0.25), (ix, iy), max(1, int(self.radius)))


@dataclass
class Shockwave:
    x: float
    y: float
    radius: float
    color: tuple[int, int, int]
    growth: float = 260
    life: float = 0.45
    max_life: float = 0.45

    def update(self, dt: float) -> bool:
        self.radius += self.growth * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf: pygame.Surface) -> None:
        a = clamp(self.life / self.max_life, 0, 1)
        width = max(1, int(5 * a))
        blit_glow(surf, self.x, self.y, int(self.radius * 0.4), self.color, int(30 * a))
        pygame.draw.circle(surf, mix((16, 30, 45), self.color, 0.7 * a), (int(self.x), int(self.y)), int(self.radius), width)


@dataclass
class Blocker:
    x: float
    y: float
    radius: float = 24
    hp: float = 600
    max_hp: float = 600
    color: tuple[int, int, int] = (100, 200, 255)

    def update(self, dt: float) -> bool:
        return self.hp <= 0

    def draw(self, surf: pygame.Surface) -> None:
        alpha = int(180 * (self.hp / max(1, self.max_hp)))
        blit_glow(surf, self.x, self.y, int(self.radius * 1.5), self.color, alpha)
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), int(self.radius), 2)
        pts = [(self.x - 10, self.y - 10), (self.x + 10, self.y - 10),
               (self.x + 10, self.y + 10), (self.x - 10, self.y + 10)]
        pygame.draw.polygon(surf, mix(self.color, (255, 255, 255), 0.4), pts, 1)


@dataclass
class PressurePlate:
    x: float
    y: float
    trigger_kind: str = "laser"
    radius: float = 18
    triggered: bool = False
    cooldown: float = 0.0
    active_timer: float = 0.0

    def update(self, dt: float) -> None:
        if self.cooldown > 0:
            self.cooldown = max(0.0, self.cooldown - dt)
        if self.active_timer > 0:
            self.active_timer = max(0.0, self.active_timer - dt)

    def try_activate(self, px: float, py: float) -> bool:
        if self.cooldown > 0:
            return False
        if dist((px, py), (self.x, self.y)) <= self.radius + 10:
            self.triggered = True
            self.cooldown = 8.0
            self.active_timer = 0.45
            return True
        return False

    def draw(self, surf: pygame.Surface) -> None:
        pulse = 0.7 + 0.3 * math.sin(pygame.time.get_ticks() * 0.006)
        col = (255, 200, 60) if self.cooldown <= 0 else (80, 80, 80)
        blit_glow(surf, self.x, self.y, int(self.radius * 1.4 * pulse), col, 30)
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), int(self.radius), 2)
        pygame.draw.line(surf, col,
                         (int(self.x), int(self.y) - 8), (int(self.x), int(self.y) + 8), 2)
        pygame.draw.line(surf, col,
                         (int(self.x) - 8, int(self.y)), (int(self.x) + 8, int(self.y)), 2)


# ---------------------------------------------------------------------------
# Projectile (as pygame.sprite.Sprite)
# ---------------------------------------------------------------------------

class Projectile(pygame.sprite.Sprite):
    def __init__(self, x, y, vx, vy, damage, color, radius=4, kind="rifle", source="player",
                 life=1.7, splash=0, slow=1, slow_time=0, poison=0, pierce=0, armor_pierce=0.0):
        super().__init__()
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.damage = damage
        self.color = color
        self.radius = radius
        self.kind = kind
        self.source = source
        self.life = life
        self.splash = splash
        self.slow = slow
        self.slow_time = slow_time
        self.poison = poison
        self.pierce = pierce
        self.hits = set()
        self.armor_pierce = armor_pierce
        self.image = None
        self.rect = pygame.Rect(x - radius, y - radius, radius * 2, radius * 2)

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.rect.center = (self.x, self.y)
        self.life -= dt
        return self.life > 0 and -80 < self.x < FIELD_W + 80 and -80 < self.y < HEIGHT + 80

    def draw(self, surf: pygame.Surface) -> None:
        nx, ny = norm(self.vx, self.vy)
        trail = 28 if self.kind in {"rocket", "rail"} else 18
        end = (int(self.x), int(self.y))
        start = (int(self.x - nx * trail), int(self.y - ny * trail))
        blit_glow(surf, self.x, self.y, max(5, int(self.radius * 2)), self.color, 45)
        pygame.draw.line(surf, mix((8, 14, 24), self.color, 0.5), start, end, max(2, int(self.radius)))
        if self.kind == "rocket":
            tail = (int(self.x - nx * 16), int(self.y - ny * 16))
            blit_glow(surf, tail[0], tail[1], 8, (255, 140, 60), 55)
            pts = [
                (int(self.x + nx * 10), int(self.y + ny * 10)),
                (int(self.x - nx * 12 - ny * 6), int(self.y - ny * 12 + nx * 6)),
                (int(self.x - nx * 12 + ny * 6), int(self.y - ny * 12 - nx * 6)),
            ]
            pygame.draw.polygon(surf, self.color, pts)
        elif self.kind == "venom":
            pygame.draw.circle(surf, self.color, end, int(self.radius) + 1)
            blit_glow(surf, end[0], end[1], 7, (120, 255, 80), 50)
        else:
            pygame.draw.circle(surf, self.color, end, int(self.radius))
            pygame.draw.circle(surf, mix(self.color, (255, 255, 255), 0.45), end, max(1, int(self.radius * 0.4)))


# ---------------------------------------------------------------------------
# Enemy (as pygame.sprite.Sprite)
# ---------------------------------------------------------------------------

class Enemy(pygame.sprite.Sprite):
    def __init__(self, kind, hp, speed, reward, radius, color, armor=0, shield=0, split=0,
                 enemy_id=0, elite=False, flying=False):
        super().__init__()
        self.kind = kind
        self.hp = hp
        self.max_hp = hp
        self.speed = speed
        self.base_speed = speed
        self.reward = reward
        self.radius = radius
        self.color = color
        self.armor = armor
        self.shield = shield
        self.split = split
        self.enemy_id = enemy_id
        self.elite = elite
        self.flying = flying
        self.boss_variant = ""
        self.boss_timer = 0
        self.boss_phase = 0
        self.heal_pulse = 0
        self.enraged = False
        self.path_index = 1
        self.x = PATH_POINTS[0][0]
        self.y = PATH_POINTS[0][1]
        self.slow_factor = 1
        self.slow_timer = 0
        self.poison_dps = 0
        self.poison_timer = 0
        self.hit_flash = 0
        self.properties = set()
        self.regen_no_damage_timer = 0.0
        self.energy_boost_timer = 0.0
        self.holo_vis_timer = 0.0
        self.holo_visible = True
        self.detected = False
        self.rect = pygame.Rect(self.x - radius, self.y - radius, radius * 2, radius * 2)

    def apply_damage(self, amount: float, ignore_armor: bool = False,
                     source_kind: str = "generic", armor_pierce: float = 0.0) -> float:
        base_source = source_kind.replace("_emp", "")
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed
        if amount <= 0:
            return 0
        if "Armored" in self.properties:
            phys = {"rifle", "blaster", "shotgun", "rocket", "sniper"}
            energy = {"laser", "tesla", "railgun", "drone"}
            if base_source in phys:
                reduction = 0.5 * (1 - armor_pierce)
                amount *= (1 - reduction)
            elif base_source in energy:
                amount *= 1.5
        if "EnergyDrain" in self.properties and base_source in {"laser", "tesla"} and not source_kind.endswith("_emp"):
            self.energy_boost_timer = 2.0
            self.speed = self.base_speed * 1.20
        real = amount if ignore_armor else max(1, amount - self.armor)
        self.hp -= real
        self.hit_flash = 0.08
        self.regen_no_damage_timer = 0.0
        return real

    def apply_slow(self, factor: float, duration: float) -> None:
        if factor < self.slow_factor:
            self.slow_factor = factor
        self.slow_timer = max(self.slow_timer, duration)

    def apply_poison(self, dps: float, duration: float) -> None:
        self.poison_dps = max(self.poison_dps, dps)
        self.poison_timer = max(self.poison_timer, duration)

    @property
    def progress(self) -> float:
        if self.path_index >= len(PATH_POINTS):
            return 9999
        tx, ty = PATH_POINTS[self.path_index]
        return self.path_index * 10000 - dist((self.x, self.y), (tx, ty))

    def update(self, dt: float) -> bool:
        self.hit_flash = max(0, self.hit_flash - dt)
        if self.slow_timer > 0:
            self.slow_timer -= dt
            if self.slow_timer <= 0:
                self.slow_factor = 1
        if self.poison_timer > 0:
            self.poison_timer -= dt
            self.hp -= self.poison_dps * dt
            if self.poison_timer <= 0:
                self.poison_dps = 0
        if "Regenerative" in self.properties and self.hp < self.max_hp:
            self.regen_no_damage_timer += dt
            if self.regen_no_damage_timer >= 1.5:
                self.hp = min(self.max_hp, self.hp + self.max_hp * 0.02 * dt)
        if "Holographic" in self.properties:
            self.holo_vis_timer -= dt
            if self.holo_vis_timer <= 0:
                self.holo_visible = not self.holo_visible
                self.holo_vis_timer = 0.3 if not self.holo_visible else 0.7
        if self.energy_boost_timer > 0:
            self.energy_boost_timer -= dt
            if self.energy_boost_timer <= 0:
                self.speed = self.base_speed
        if self.kind == "berserker":
            # تزداد السرعة كلما نقصت الصحة
            hp_ratio = self.hp / self.max_hp
            self.speed = self.base_speed * (1 + (1 - hp_ratio) * 0.8)
        if self.path_index >= len(PATH_POINTS):
            return True
        tx, ty = PATH_POINTS[self.path_index]
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        step = self.speed * self.slow_factor * dt
        if d <= step:
            self.x, self.y = tx, ty
            self.path_index += 1
            self.rect.center = (self.x, self.y)
            return self.path_index >= len(PATH_POINTS)
        nx, ny = dx / d, dy / d
        self.x += nx * step
        self.y += ny * step
        self.rect.center = (self.x, self.y)
        return False

    def is_targetable(self, camo_detect: bool = False) -> bool:
        if "Holographic" in self.properties and not self.holo_visible:
            return False
        if "Camo" in self.properties and not self.detected and not camo_detect:
            return False
        return True

    def draw(self, surf: pygame.Surface, font_small: pygame.font.Font) -> None:
        if "Holographic" in self.properties and not self.holo_visible:
            return
        if "Camo" in self.properties and not self.detected:
            ghost = pygame.Surface((int(self.radius * 4), int(self.radius * 4)), pygame.SRCALPHA)
            pygame.draw.circle(ghost, (*self.color, 40), (int(self.radius * 2), int(self.radius * 2)), int(self.radius))
            surf.blit(ghost, (int(self.x - self.radius * 2), int(self.y - self.radius * 2)))
            return
        flash = self.hit_flash / 0.08 if self.hit_flash > 0 else 0
        body = mix(self.color, (255, 255, 255), 0.45 * flash)
        if self.hit_flash > 0:
            blit_glow(surf, self.x, self.y, int(self.radius + 10), (255, 255, 255), int(60 * flash))
        if self.slow_factor < 0.95:
            blit_glow(surf, self.x, self.y, int(self.radius + 8), (100, 200, 255), 25)
        if self.poison_timer > 0:
            blit_glow(surf, self.x, self.y, int(self.radius + 6), (100, 255, 80), 22)
        if "Regenerative" in self.properties and self.regen_no_damage_timer >= 1.5:
            blit_glow(surf, self.x, self.y, int(self.radius + 6), (120, 255, 150), 18)
        cx, cy = draw_enemy_sprite(
            surf, self.kind, self.x, self.y, self.radius, self.color, body,
            self.path_index, pygame.time.get_ticks(), self.elite, self.boss_variant,
            self.enraged, font_small,
        )
        bar_y = cy - int(self.radius) - (22 if self.kind == "boss" else 12)
        bar_w = 92 if self.kind == "boss" else int(self.radius * 2.6)
        bar_h = 7 if self.kind == "boss" else 5
        ratio = clamp(self.hp / max(1, self.max_hp), 0, 1)
        shield_r = clamp(self.shield / max(1, self.max_hp * 0.6), 0, 1) if self.shield > 0 else 0
        draw_hp_bar(surf, cx, bar_y, bar_w, bar_h, ratio, shield_r)
        self._draw_property_icons(surf, font_small)

    def _draw_property_icons(self, surf: pygame.Surface, font: pygame.font.Font) -> None:
        if not self.properties:
            return
        labels = {"Armored": "A", "Camo": "C", "EnergyDrain": "E",
                  "Regenerative": "R", "Holographic": "H"}
        x = int(self.x) - len(self.properties) * 8
        y = int(self.y) - int(self.radius) - 24
        for prop in sorted(self.properties):
            col = {
                "Armored": (160, 160, 190),
                "Camo": (40, 200, 80),
                "EnergyDrain": (100, 180, 255),
                "Regenerative": (120, 255, 150),
                "Holographic": (200, 140, 255),
            }.get(prop, (200, 200, 200))
            lbl = labels.get(prop, prop[0])
            img = font.render(lbl, True, col)
            blit_glow(surf, x + 4, y + 4, 6, col, 25)
            surf.blit(img, (x, y))
            x += 14


# ---------------------------------------------------------------------------
# Tower (as pygame.sprite.Sprite)
# ---------------------------------------------------------------------------

class Tower(pygame.sprite.Sprite):
    def __init__(self, x, y, kind, pad_index, invested=0):
        super().__init__()
        self.x = x
        self.y = y
        self.kind = kind
        self.pad_index = pad_index
        self.level = 1
        self.cooldown = 0
        self.angle = 0
        self.target_mode = "first"
        self.invested = invested
        self.path_a = 0
        self.path_b = 0
        self.spec_name = ""
        self.overclock_timer = 0.0
        self.overclock_penalty = 0.0
        self.damage_boost = 1.0
        self.anti_air = TOWERS.get(kind, {}).get("anti_air", False)
        self.support = TOWERS.get(kind, {}).get("support", False)
        self.rect = pygame.Rect(x - 32, y - 32, 64, 64)

    def stats(self, perks: dict[str, float]) -> dict[str, float]:
        base = TOWERS[self.kind]
        lvl = self.level - 1
        chain_bonus = 0
        if self.kind == "tesla":
            chain_bonus = perks.get("tesla_chain", 0)
        elif self.kind == "drone":
            chain_bonus = perks.get("drone_chain", 0)

        dmg_mult = (1 + lvl * 0.55) * perks.get("tower_damage", 1) * self.damage_boost
        cd_mult = (0.92 ** lvl) * perks.get("tower_cooldown", 1)

        if self.overclock_timer > 0:
            dmg_mult *= 2.0
            cd_mult *= 0.5
        elif self.overclock_penalty > 0:
            dmg_mult *= 0.5
            cd_mult *= 2.0

        # تأثير الطقس على المدى (مثال: الضباب يقلل المدى)
        if perks.get("weather_fog", False):
            range_mult = 0.7
        else:
            range_mult = 1.0

        paths = TOWER_PATHS.get(self.kind, {})
        path_a_data = paths.get("A", {})
        path_b_data = paths.get("B", {})
        for lvl_key, mods in path_a_data.get("levels", {}).items():
            if self.path_a >= int(lvl_key):
                dmg_mult *= mods.get("damage_mult", 1.0)
                cd_mult *= mods.get("cd_mult", 1.0)
        for lvl_key, mods in path_b_data.get("levels", {}).items():
            if self.path_b >= int(lvl_key):
                dmg_mult *= mods.get("damage_mult", 1.0)
                cd_mult *= mods.get("cd_mult", 1.0)

        extra_pierce = 0
        extra_splash = 0
        extra_chain = 0
        if self.path_b >= 1 and "B" in paths:
            b_lv1 = paths["B"].get("levels", {}).get(1, {})
            extra_pierce = b_lv1.get("pierce", 0)
            extra_splash = b_lv1.get("splash", 0)
            extra_chain = b_lv1.get("chain", 0)

        return {
            "range":    (base["range"] + (self.level - 1) * 18) * range_mult,
            "damage":   base["damage"] * dmg_mult,
            "cooldown": max(0.045, base["cooldown"] * cd_mult),
            "splash":   base.get("splash", 0) + (self.level - 1) * 10
                        + perks.get("rocket_splash", 0) + extra_splash,
            "chain":    int(base.get("chain", 0) + (self.level - 1) + chain_bonus + extra_chain),
            "slow":     max(0.25, base.get("slow", 1) - perks.get("cryo_power", 0)),
            "slow_time":base.get("slow_time", 0) + perks.get("cryo_time", 0),
            "pierce":   int(base.get("pierce", 0) + extra_pierce),
        }

    def update(self, dt: float) -> None:
        self.cooldown = max(0, self.cooldown - dt)
        if self.overclock_timer > 0:
            self.overclock_timer = max(0.0, self.overclock_timer - dt)
            if self.overclock_timer == 0:
                self.overclock_penalty = 5.0
        elif self.overclock_penalty > 0:
            self.overclock_penalty = max(0.0, self.overclock_penalty - dt)

    def needs_crosspath(self) -> bool:
        if self.level == 3 and self.path_a == 0 and self.path_b == 0:
            return True
        if self.level == 5 and self.path_a + self.path_b < 2:
            return True
        return False

    def apply_crosspath(self, branch: str) -> None:
        paths = TOWER_PATHS.get(self.kind, {})
        if branch == "A":
            self.path_a += 1
            self.spec_name = paths.get("A", {}).get("name", "A")
        else:
            self.path_b += 1
            self.spec_name = paths.get("B", {}).get("name", "B")

    def find_target(self, enemies: list[Enemy], range_: float,
                    camo_detect: bool = False) -> Enemy | None:
        r2 = range_ * range_
        best: Enemy | None = None
        best_value = -10**18
        for e in enemies:
            if not e.is_targetable(camo_detect):
                continue
            if e.flying and not self.anti_air:
                continue
            dx, dy = e.x - self.x, e.y - self.y
            if dx * dx + dy * dy > r2:
                continue
            if self.target_mode == "strong":
                value = e.hp
            elif self.target_mode == "last":
                value = -e.progress
            elif self.target_mode == "near":
                value = -(dx * dx + dy * dy)
            else:
                value = e.progress
            if best is None or value > best_value:
                best = e
                best_value = value
        return best

    def draw(self, surf: pygame.Surface, selected: bool = False, tick: int = 0) -> None:
        art = get_art()
        cx, cy = int(self.x), int(self.y)
        base = art.tower_base(self.kind)
        surf.blit(base, (cx - base.get_width() // 2, cy - base.get_height() // 2 + 2))
        draw_tower_turret(surf, self.kind, cx, cy, self.angle, self.level, tick, selected)
        draw_tower_level_badge(surf, cx, cy, self.level, art)
        if self.overclock_timer > 0:
            blit_glow(surf, cx, cy, 36, (255, 220, 60), 55)
        elif self.overclock_penalty > 0:
            blit_glow(surf, cx, cy, 32, (180, 80, 80), 30)
        if selected and self.spec_name:
            from .settings import COLORS
            try:
                font = pygame.font.Font(None, 17)
                img = font.render(self.spec_name, True, COLORS["gold"])
                surf.blit(img, (cx - img.get_width() // 2, cy - 42))
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Player (as pygame.sprite.Sprite)
# ---------------------------------------------------------------------------

class Player(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.x = 130
        self.y = 130
        self.speed = 320
        self.weapon = "rifle"
        self.cooldown = 0
        self.angle = 0
        self.hp_flash = 0
        self.move_anim = 0
        self.dash_cd = 0
        self.dash_flash = 0
        self.gold_rush_active = False
        self.gold_rush_timer = 0.0
        self.gold_rush_cd = 0.0
        self.GOLD_RUSH_DURATION = 6.0
        self.GOLD_RUSH_COOLDOWN = 45.0
        self.overclock_cd = 0.0
        self.OVERCLOCK_COOLDOWN = 30.0
        self.move_x = 0
        self.move_y = 0
        self.rect = pygame.Rect(self.x - 16, self.y - 16, 32, 32)

    def update(self, dt: float, keys, mouse_pos: tuple[int, int],
               perks: dict[str, float]) -> None:
        # استخدام مدخلات لوحة المفاتيح أو الجويستيك
        dx = (1 if keys[pygame.K_d] or keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_a] or keys[pygame.K_LEFT] else 0)
        dy = (1 if keys[pygame.K_s] or keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_w] or keys[pygame.K_UP] else 0)
        if abs(self.move_x) > 0.1:
            dx = self.move_x
        if abs(self.move_y) > 0.1:
            dy = self.move_y
        nx, ny = norm(dx, dy)
        moving = abs(dx) > 0 or abs(dy) > 0
        self.move_anim = self.move_anim + dt if moving else max(0, self.move_anim - dt * 4)
        self.dash_cd = max(0, self.dash_cd - dt)
        self.dash_flash = max(0, self.dash_flash - dt)
        spd = self.speed * perks.get("player_speed", 1)
        if moving and self.dash_cd <= 0 and (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]):
            dash_power = 112 * perks.get("dash_power", 1)
            self.x = clamp(self.x + nx * dash_power, 20, FIELD_W - 20)
            self.y = clamp(self.y + ny * dash_power, 20, HEIGHT - 20)
            self.dash_cd = 1.15 * perks.get("dash_cd", 1)
            self.dash_flash = 0.18
        self.x = clamp(self.x + nx * spd * dt, 20, FIELD_W - 20)
        self.y = clamp(self.y + ny * spd * dt, 20, HEIGHT - 20)
        self.angle = angle_to((self.x, self.y), mouse_pos)
        self.cooldown = max(0, self.cooldown - dt)
        self.hp_flash = max(0, self.hp_flash - dt)
        if self.gold_rush_active:
            self.gold_rush_timer -= dt
            if self.gold_rush_timer <= 0:
                self.gold_rush_active = False
                self.gold_rush_cd = self.GOLD_RUSH_COOLDOWN
        elif self.gold_rush_cd > 0:
            self.gold_rush_cd = max(0.0, self.gold_rush_cd - dt)
        if self.overclock_cd > 0:
            self.overclock_cd = max(0.0, self.overclock_cd - dt)
        self.rect.center = (self.x, self.y)

    def activate_gold_rush(self) -> bool:
        if self.gold_rush_cd > 0 or self.gold_rush_active:
            return False
        self.gold_rush_active = True
        self.gold_rush_timer = self.GOLD_RUSH_DURATION
        return True

    def draw(self, surf: pygame.Surface, tick: int = 0) -> None:
        if self.dash_flash > 0:
            trail_alpha = int(120 * self.dash_flash / 0.18)
            trail = pygame.Surface((70, 70), pygame.SRCALPHA)
            pygame.draw.circle(trail, (120, 200, 255, trail_alpha), (35, 35), 23, 3)
            surf.blit(trail, (int(self.x) - 35, int(self.y) - 35))
        if self.gold_rush_active:
            blit_glow(surf, self.x, self.y, 32, (255, 211, 115), 50)
        draw_operator(surf, self.x, self.y, self.angle, self.weapon, self.move_anim, tick, self.hp_flash)

    def fire(self, mouse_pos: tuple[int, int], perks: dict[str, float]) -> list[Projectile]:
        data = WEAPONS[self.weapon]
        cd = data["cooldown"] * perks.get("player_cooldown", 1)
        if self.weapon == "railgun":
            cd *= perks.get("railgun_cd", 1.0)
        if self.cooldown > 0:
            return []
        self.cooldown = cd
        ang = angle_to((self.x, self.y), mouse_pos)
        shots: list[Projectile] = []
        count = int(data.get("pellets", 1))
        for i in range(count):
            spread = 0 if count == 1 else random.uniform(-0.23, 0.23)
            a = ang + spread
            vx, vy = math.cos(a) * data["speed"], math.sin(a) * data["speed"]
            pierce = int(perks.get("player_pierce", 0)) + int(data.get("pierce", 0))
            if self.weapon == "railgun":
                pierce += int(perks.get("railgun_pierce", 0))
            damage = data["damage"] * perks.get("player_damage", 1)
            if self.weapon == "railgun":
                damage *= perks.get("railgun_damage", 1.0)
            ap = perks.get("ap_rounds", 0.0)
            shots.append(Projectile(
                self.x + math.cos(a) * 30,
                self.y + math.sin(a) * 30,
                vx, vy, damage, data["color"],
                radius=4 if self.weapon == "railgun" else 5 if self.weapon != "venom" else 7,
                kind="rail" if self.weapon == "railgun" else self.weapon,
                source="player",
                poison=data.get("poison", 0) * perks.get("poison_power", 1),
                pierce=pierce,
                armor_pierce=ap,
            ))
        return shots