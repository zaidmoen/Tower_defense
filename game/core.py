# core.py
from __future__ import annotations

import json
import math
import random
import webbrowser
from pathlib import Path

import pygame

from .art_cache import ArtCache
from .audio import AudioManager
from .cards import Card, apply_card as apply_card_effect, roll_cards
from .entities import (
    Enemy, FloatingText, DamageNumber, spawn_damage_number,
    Particle, Player, Projectile, Shockwave, Tower, Blocker, PressurePlate,
)
from .fx import DangerZone, HitRing, MuzzleFlash, WaveBanner
from .meta import (
    ACHIEVEMENTS,
    META_UPGRADES,
    check_achievements,
    cores_for_run,
    merge_meta,
    meta_start_bonuses,
    upgrade_cost,
)
from .settings import (
    COLORS,
    DIFFICULTIES,
    FIELD_W,
    FPS,
    HEIGHT,
    MAX_BASE_HP,
    PAD_SIZE,
    PATH_POINTS,
    PATH_WIDTH,
    SAVE_PATH,
    TOWERS,
    UI_W,
    VICTORY_WAVE,
    WEAPONS,
    WIDTH,
)
from .synergies import (
    SYNERGY_LABELS,
    active_synergies,
    blaster_cryo_active,
    drone_laser_active,
    drone_tesla_active,
    rocket_cryo_active,
    sniper_bonus_vs_slow,
    tesla_laser_active,
    tower_kinds_near,
)
from .utils import clamp, dist, distance_to_polyline, mix
from .visuals import blit_glow, draw_beam_glow, make_scanlines, make_vignette
from .neon_fx import NeonOverkillRenderer
from .game_modes import (
    MODE_NAMES, MODE_DESCRIPTIONS, MODE_COLORS,
    apply_mode, check_mode_victory, DEFLATION_WAVES,
)
from .daily_challenge import (
    DailyRng, generate_daily_spawn_queue, generate_daily_cards,
    save_daily_result, get_daily_best_today, is_daily_completed_today,
)
from .tower_ui import draw_crosspath_panel, draw_tower_tooltip, draw_enemy_tooltip
from .weather import WeatherSystem
from .daily_quests import DailyQuestSystem
from .telemetry import Telemetry


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Sentinel Route Reborn - Pygame-ce")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
        self.clock = pygame.time.Clock()
        self.font_xl = pygame.font.Font(None, 60)
        self.font_lg = pygame.font.Font(None, 36)
        self.font_md = pygame.font.Font(None, 25)
        self.font_sm = pygame.font.Font(None, 18)
        self.font_hud = pygame.font.Font(None, 21)
        self.art = ArtCache()
        self.audio = AudioManager()
        self.world_buffer = pygame.Surface((FIELD_W, HEIGHT)).convert()
        self.neon_fx = NeonOverkillRenderer(FIELD_W, HEIGHT)
        self.ui_panel = self._make_ui_panel()
        self.background = self.make_background()
        self.path_surface = self.make_path_surface()
        self.pads = self.generate_pads()
        self.save_file = Path(SAVE_PATH)
        self.save_file.parent.mkdir(parents=True, exist_ok=True)
        self.best_score = 0
        self.best_wave = 0
        self.total_kills = 0
        self.total_runs = 0

        self.settings = {
            "screen_shake": True,
            "particles": True,
            "sound": True,
            "performance_mode": False,
            "show_fps": True,
            "graphics_quality": "psycho",
            "bloom": True,
            "fog": True,
            "chromatic": True,
            "support_url": "https://itch.io",
        }
        self.meta = merge_meta({})
        self.difficulty = "normal"
        self.game_mode = "normal"

        self.load_save()
        self.diff_keys = list(DIFFICULTIES.keys())
        self.mode_keys = list(MODE_NAMES.keys())
        if self.difficulty not in self.diff_keys:
            self.difficulty = "normal"
        if self.game_mode not in self.mode_keys:
            self.game_mode = "normal"
        self.fps_smooth = FPS
        self.frame_ms_smooth = 1000.0 / FPS
        self.frame_ms_peak = self.frame_ms_smooth
        self.telemetry = Telemetry()
        self.telemetry.track("session_start", {"difficulty": self.difficulty, "mode": self.game_mode})
        self.achievement_toast: list[tuple[str, float]] = []
        self.run_cores_earned = 0
        self.menu_stars = self._init_menu_stars()
        self.running = True
        self.state = "menu"
        self.notice = "Press ENTER to launch the run."

        # NEW: Weather and Daily Quests
        self.weather = WeatherSystem()
        self.daily_quests = DailyQuestSystem()

        self.restart_run(to_menu=True)

    # ---------- helpers ----------
    def _safe_int(self, value: object, default: int = 0, lo: int = 0, hi: int = 999_999_999) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return default
        return int(clamp(number, lo, hi))

    def _clean_settings(self) -> None:
        bool_defaults = {
            "screen_shake": True,
            "particles": True,
            "sound": True,
            "performance_mode": False,
            "show_fps": True,
            "bloom": True,
            "fog": True,
            "chromatic": True,
        }
        for key, default in bool_defaults.items():
            value = self.settings.get(key, default)
            self.settings[key] = value if isinstance(value, bool) else default
        if self.settings.get("graphics_quality") not in {"low", "medium", "ultra", "psycho"}:
            self.settings["graphics_quality"] = "psycho"
        support_url = self.settings.get("support_url", "https://itch.io")
        if not isinstance(support_url, str) or not support_url.startswith(("http://", "https://")):
            self.settings["support_url"] = "https://itch.io"

    def load_save(self) -> None:
        try:
            data = json.loads(self.save_file.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        data = data if isinstance(data, dict) else {}
        save_version = self._safe_int(data.get("save_version", 1), default=1, lo=1, hi=999)
        if save_version < 2:
            # v2 introduced game_mode and extended meta counters.
            data["save_version"] = 2
            if "game_mode" not in data:
                data["game_mode"] = "normal"
        self.best_score = self._safe_int(data.get("best_score", 0))
        self.best_wave = self._safe_int(data.get("best_wave", 0), hi=999)
        self.total_kills = self._safe_int(data.get("total_kills", 0))
        self.total_runs = self._safe_int(data.get("total_runs", 0))

        saved_settings = data.get("settings", {})
        if isinstance(saved_settings, dict):
            for key in self.settings:
                if key in saved_settings:
                    self.settings[key] = saved_settings[key]
        self._clean_settings()

        saved_meta = data.get("meta", {})
        self.meta = merge_meta(saved_meta if isinstance(saved_meta, dict) else {})

        saved_difficulty = data.get("difficulty")
        if isinstance(saved_difficulty, str) and saved_difficulty in DIFFICULTIES:
            self.difficulty = saved_difficulty
        saved_mode = data.get("game_mode")
        if isinstance(saved_mode, str) and saved_mode in MODE_NAMES:
            self.game_mode = saved_mode

        self.audio.set_enabled(self.settings.get("sound", True))

    def save(self) -> None:
        try:
            existing = json.loads(self.save_file.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
        existing = existing if isinstance(existing, dict) else {}
        data = {
            "save_version": 2,
            "best_score": self.best_score,
            "best_wave": self.best_wave,
            "total_kills": self.total_kills,
            "total_runs": self.total_runs,
            "settings": self.settings,
            "meta": self.meta,
            "difficulty": self.difficulty,
            "game_mode": self.game_mode,
        }
        existing.update(data)
        try:
            self.save_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")
        except Exception:
            pass

    def restart_run(self, to_menu: bool = False) -> None:
        if not to_menu:
            self.total_runs += 1
            self.save()
            self.telemetry.track("run_start", {"difficulty": self.difficulty, "mode": self.game_mode})
        self.player = Player()
        bonuses = meta_start_bonuses(self.meta["upgrade_levels"])
        diff = DIFFICULTIES.get(self.difficulty, DIFFICULTIES["normal"])
        self.gold = int(190 + bonuses["start_gold"] * diff["gold"])
        self.max_base_hp = min(MAX_BASE_HP, 18 + int(bonuses["base_hp"]))
        self.base_hp = self.max_base_hp
        self.score = 0
        self.wave = 0
        self.kills = 0
        self.boss_kills_run = 0
        self.orbital_strikes_run = 0
        self.wave_leaked = False
        self.wave_no_leak = False
        self.flawless_streak = 0
        self.kill_chain = 0
        self.kill_chain_timer = 0.0
        self.last_wave_summary = ""
        self.spawn_queue: list[str] = []
        self.spawn_timer = 0
        self.wave_break = 0.8

        # Sprite groups
        self.enemies_group = pygame.sprite.Group()
        self.projectiles_group = pygame.sprite.Group()
        self.towers_group = pygame.sprite.Group()
        self.particles_group = pygame.sprite.Group()

        # Other effects
        self.texts: list[FloatingText] = []
        self.dmg_numbers: list[DamageNumber] = []
        self.shockwaves: list[Shockwave] = []
        self.muzzle_flashes: list[MuzzleFlash] = []
        self.hit_rings: list[HitRing] = []
        self.wave_banners: list[WaveBanner] = []
        self.danger_zones: list[DangerZone] = []
        self.disabled_towers: dict[int, float] = {}
        self.beams: list[tuple[tuple[float, float], tuple[float, float], tuple[int, int, int], float]] = []
        self.lightning: list[tuple[list[tuple[float, float]], tuple[int, int, int], float]] = []
        self.blockers: list[Blocker] = []
        self.pressure_plates: list[PressurePlate] = []

        self.selected_tower = "blaster"
        self.selected_pad: int | None = None
        self.cards: list[Card] = []
        self.owned_card_keys: list[str] = []

        self.perks = {
            "tower_damage": bonuses["tower_dmg"],
            "tower_cooldown": 1.0,
            "player_damage": bonuses["operator_dmg"],
            "player_cooldown": 1.0,
            "player_speed": 1.0,
            "player_pierce": 0,
            "gold_bonus": 1.0,
            "enemy_speed": diff["speed"],
            "enemy_hp": diff["hp"],
            "score_mult": diff["score"],
            "rocket_splash": 0.0,
            "tesla_chain": 0.0,
            "cryo_power": 0.0,
            "cryo_time": 0.0,
            "poison_power": 1.0,
            "orbital_cd": bonuses["orbital_cd"],
            "build_discount": 0.0,
            "synergy_cryo_sniper": 1.0,
            "synergy_tesla_laser": 1.0,
            "toxic_rockets": 0.0,
            "leak_guard": 0.0,
            "blaster_double": 0,
            "gold_rush_waves": 0,
            "last_stand": 0,
            "swarm_bane": 1.0,
            "interest_bonus": bonuses["interest"],
            "dash_cd": 1.0,
            "dash_power": 1.0,
            "boss_damage": 1.0,
            "phase_damage": 1.0,
            "drone_damage": 1.0,
            "drone_chain": 0,
            "railgun_damage": 1.0,
            "railgun_cd": 1.0,
            "railgun_pierce": 0,
            "resource_extractor": 0,
            "bounty_gold": 1.0,
            "bounty_hp": 1.0,
            "camo_detect": 0,
            "ap_rounds": 0.0,
            "adaptive_ammo": 1.0,
            "emp_surge": 0,
            "tower_vs_armored": 1.0,
            "air_damage": 1.0,
            "berserker_rage": 1.0,
            "shield_breaker": 1.0,
            "support_network": 1.0,
            "mortar_barrage": 0,
            "weather_control": 0,
            "golden_touch_waves": 0,
            "holo_decoy": 0,
            "reflective_shield": 0.0,
            "elite_hunter": 0,
            "air_strike": 0,
            "tower_link": 0.0,
            "adrenaline": 0,
            "magnetic_field": 0.0,
            "gemini": 0,
            "weather_fog": False,
        }
        self.wave_modifiers: set[str] = set()
        self.orbital_cd = 0
        self.orbital_target: tuple[int, int] | None = None
        self.orbital_timer = 0
        self.screen_shake = 0
        self.enemy_id = 1
        self.run_time = 0.0
        self.run_finalized = False
        self.game_mode = getattr(self, "game_mode", "normal")
        self.skip_cards = False
        self.deflation_mode = False
        self.wave_break_duration = 0.8
        self.apo_spawn_extra = 0
        self.resource_extractor_timer = 0.0
        self.crosspath_tower: Tower | None = None
        self.daily_rng_wave = None
        self.daily_rng_card = None
        if self.game_mode == "daily":
            self.daily_rng_wave = DailyRng("wave")
            self.daily_rng_card = DailyRng("card")
        self.state = "menu" if to_menu else "playing"
        if not to_menu:
            apply_mode(self, self.game_mode)
            self._place_pressure_plates()
            self.start_wave()
            self.audio.play_music()

    # ---------- setup ----------
    def make_background(self) -> pygame.Surface:
        surf = pygame.Surface((FIELD_W, HEIGHT)).convert()
        for y in range(HEIGHT):
            t = y / HEIGHT
            color = mix((5, 10, 18), (18, 38, 58), t ** 0.85)
            pygame.draw.line(surf, color, (0, y), (FIELD_W, y))
        rng = random.Random(11)
        for _ in range(60):
            x, y = rng.randint(0, FIELD_W), rng.randint(0, HEIGHT - 140)
            r = rng.randint(30, 90)
            col = rng.choice([(20, 50, 80), (15, 70, 90), (30, 55, 85)])
            blob = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(blob, (*col, 28), (r, r), r)
            surf.blit(blob, (x - r, y - r))
        for x in range(0, FIELD_W, 80):
            pygame.draw.line(surf, (14, 28, 42), (x, 0), (x, HEIGHT))
        for y in range(0, HEIGHT, 80):
            pygame.draw.line(surf, (14, 28, 42), (0, y), (FIELD_W, y))
        rng = random.Random(21)
        for _ in range(35):
            x = rng.randint(20, FIELD_W - 20)
            y = rng.randint(30, HEIGHT - 140)
            r = rng.randint(14, 40)
            pygame.draw.circle(surf, mix((30, 60, 90), (8, 14, 22), 0.5), (x, y), r, 1)
        horizon = HEIGHT - 128
        pygame.draw.rect(surf, (4, 8, 14), (0, horizon, FIELD_W, HEIGHT - horizon))
        x = -30
        rng = random.Random(31)
        while x < FIELD_W:
            w = rng.randint(36, 82)
            h = rng.randint(80, 200)
            top = horizon - h
            pygame.draw.rect(surf, (10, 20, 32), (x, top, w, h))
            pygame.draw.rect(surf, (18, 35, 52), (x, top, w, h), 1)
            for wx in range(x + 6, x + w - 5, 12):
                for wy in range(top + 8, horizon - 8, 18):
                    if (wx + wy) % 7 < 3:
                        glow = rng.choice([(40, 80, 110), (90, 70, 40), (50, 90, 70)])
                        pygame.draw.rect(surf, glow, (wx, wy, 4, 6))
            x += rng.randint(28, 52)
        star_rng = random.Random(7)
        for _ in range(90):
            sx, sy = star_rng.randint(10, FIELD_W - 10), star_rng.randint(10, horizon - 20)
            b = star_rng.randint(80, 200)
            pygame.draw.circle(surf, (b, b + 20, b + 40), (sx, sy), star_rng.randint(1, 2))
        return surf

    def make_path_surface(self) -> pygame.Surface:
        surf = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        pts = PATH_POINTS
        pygame.draw.lines(surf, (2, 5, 10), False, pts, PATH_WIDTH + 34)
        pygame.draw.lines(surf, (12, 22, 34), False, pts, PATH_WIDTH + 22)
        pygame.draw.lines(surf, (45, 38, 32), False, pts, PATH_WIDTH + 6)
        pygame.draw.lines(surf, (100, 82, 62), False, pts, PATH_WIDTH - 8)
        pygame.draw.lines(surf, (170, 145, 108), False, pts, PATH_WIDTH - 18)
        pygame.draw.lines(surf, (220, 195, 140), False, pts, 4)
        glow_pts = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        pygame.draw.lines(glow_pts, (126, 209, 255, 40), False, pts, 8)
        surf.blit(glow_pts, (0, 0))
        for i, (px, py) in enumerate(pts[:-1]):
            pygame.draw.circle(surf, (40, 80, 110), (px, py), 12)
            pygame.draw.circle(surf, (90, 180, 220), (px, py), 7)
            pygame.draw.circle(surf, (180, 235, 255), (px, py), 3)
        ex, ey = pts[-1]
        blit_glow(surf, ex, ey, 28, (102, 185, 255), 35)
        return surf

    def generate_pads(self) -> list[tuple[int, int]]:
        pads: list[tuple[int, int]] = []
        for y in range(44, HEIGHT - 82, 36):
            for x in range(44, FIELD_W - 35, 36):
                d = distance_to_polyline((x, y), PATH_POINTS)
                if PATH_WIDTH / 2 + 12 < d < PATH_WIDTH / 2 + 78:
                    if dist((x, y), PATH_POINTS[0]) > 58 and dist((x, y), PATH_POINTS[-1]) > 78:
                        pads.append((x, y))
        return pads

    def _place_pressure_plates(self) -> None:
        rng = random.Random(self.wave if hasattr(self, 'wave') else 1)
        candidates = [(320, 170), (120, 330), (460, 355), (760, 425), (170, 615)]
        rng.shuffle(candidates)
        kinds = ["laser", "mine", "laser"]
        for i, (px, py) in enumerate(candidates[:3]):
            self.pressure_plates.append(PressurePlate(float(px), float(py),
                                                       trigger_kind=kinds[i % len(kinds)]))

    def _make_ui_panel(self) -> pygame.Surface:
        panel = pygame.Surface((UI_W, HEIGHT)).convert()
        panel.fill(COLORS["panel"])
        for y in range(0, HEIGHT, 4):
            t = y / HEIGHT
            shade = mix(COLORS["panel"], COLORS["panel2"], (y % 80) / 80 * 0.15)
            pygame.draw.line(panel, shade, (0, y), (UI_W, y))
        pygame.draw.line(panel, (42, 78, 110), (0, 0), (0, HEIGHT), 3)
        pygame.draw.line(panel, (22, 40, 58), (UI_W - 1, 0), (UI_W - 1, HEIGHT))
        return panel

    def _init_menu_stars(self) -> list[dict]:
        rng = random.Random(99)
        return [
            {"x": rng.randint(20, FIELD_W - 20), "y": rng.randint(20, HEIGHT - 20),
             "spd": rng.uniform(8, 22), "size": rng.randint(1, 3)}
            for _ in range(48)
        ]

    def _boss_variant(self) -> str:
        cycle = ((self.wave // 5) - 1) % 4
        return ("bulwark", "brood", "nullifier", "omega")[cycle]

    def _roll_wave_modifiers(self) -> set[str]:
        mods: set[str] = set()
        if self.wave >= 3 and self.wave % 3 == 0:
            mods.add("surge")
        if self.wave >= 4 and self.wave % 4 == 0:
            mods.add("fortified")
        if self.wave >= 7 and self.wave % 6 == 1:
            mods.add("elite")
        if self.difficulty == "nightmare" and self.wave >= 2:
            nightmare_cycle = ("surge", "fortified", "elite", "phase")
            mods.add(nightmare_cycle[self.wave % len(nightmare_cycle)])
        return mods

    def _wave_modifier_text(self) -> str:
        labels = {
            "surge": "SURGE: enemies move faster",
            "fortified": "FORTIFIED: extra armor and shields",
            "elite": "ELITE: more elite spawns",
            "phase": "PHASE: phase enemies breach the route",
        }
        return " | ".join(labels[m] for m in ("surge", "fortified", "elite", "phase") if m in self.wave_modifiers)

    def _cycle_difficulty(self, direction: int) -> None:
        i = self.diff_keys.index(self.difficulty)
        self.difficulty = self.diff_keys[(i + direction) % len(self.diff_keys)]
        self.save()
        self.audio.play("ui")

    def _cycle_mode(self, direction: int = 1) -> None:
        i = self.mode_keys.index(self.game_mode)
        self.game_mode = self.mode_keys[(i + direction) % len(self.mode_keys)]
        self.notice = f"Mode: {MODE_NAMES[self.game_mode]}"
        self.save()
        self.audio.play("ui")

    def start_wave(self) -> None:
        self.wave += 1
        self.telemetry.track("wave_start", {"wave": self.wave, "mode": self.game_mode})
        rng = self.daily_rng_wave if getattr(self, "game_mode", "normal") == "daily" else random
        self.wave_modifiers = set()

        # Apply weather effects to perks
        weather = self.weather.get_effect()
        self.perks["weather_fog"] = (weather == "fog")
        if weather == "rain":
            self.perks["enemy_speed"] *= 0.9
        elif weather == "storm":
            self.perks["enemy_speed"] *= 1.1
            self.perks["tower_damage"] *= 1.2

        if getattr(self, "game_mode", "normal") == "daily":
            self.spawn_queue = generate_daily_spawn_queue(self.wave, rng)
        else:
            amount = 7 + self.wave * 2 + getattr(self, "apo_spawn_extra", 0)
            if self.wave % 5 == 0:
                amount += 4
            self.spawn_queue = []
            for i in range(amount):
                r = rng.random()
                if self.wave >= 10 and r < 0.08:
                    self.spawn_queue.append("airborne")
                elif self.wave >= 7 and r < 0.10:
                    self.spawn_queue.append("berserker")
                elif self.wave >= 8 and r < 0.12:
                    self.spawn_queue.append("shielder")
                elif "phase" in self.wave_modifiers and r < 0.2:
                    self.spawn_queue.append("phase")
                elif self.wave >= 9 and r < 0.08:
                    self.spawn_queue.append("phase")
                elif self.wave >= 8 and r < 0.12:
                    self.spawn_queue.append("healer")
                elif self.wave >= 6 and r < 0.18:
                    self.spawn_queue.append("armored")
                elif self.wave >= 4 and r < 0.25:
                    self.spawn_queue.append("swarm")
                elif self.wave >= 7 and r < 0.30:
                    self.spawn_queue.append("shield")
                elif self.wave >= 5 and r < 0.36:
                    self.spawn_queue.append("brute")
                elif self.wave >= 3 and r < 0.45:
                    self.spawn_queue.append("runner")
                elif self.wave >= 6 and r < 0.50:
                    self.spawn_queue.append("splitter")
                else:
                    self.spawn_queue.append("grunt")
            if self.wave % 5 == 0:
                self.spawn_queue.append("boss")
                self.audio.play("boss_warn")

        self.wave_break = getattr(self, "wave_break_duration", 0.8)
        self.audio.play("wave")
        mods = ", ".join([m.upper() for m in self.wave_modifiers])
        banner_color = COLORS["red"] if self.wave % 5 == 0 else COLORS["blue"]
        if mods:
            self.wave_banners.append(WaveBanner(f"WAVE {self.wave}", "MODS: " + mods, banner_color))
        else:
            self.wave_banners.append(WaveBanner(f"WAVE {self.wave}", "INCOMING", banner_color))
        self.wave_leaked = False
        self.notice = f"Wave {self.wave} incoming."
        self.burst(PATH_POINTS[0][0], PATH_POINTS[0][1], COLORS["green"], 22, 180)
        if self.settings.get("screen_shake", True):
            self.screen_shake = 0.15

    def enemy_factory(self, kind: str, elite: bool = False) -> Enemy:
        hp_scale = (1 + self.wave * 0.16) * self.perks.get("enemy_hp", 1) * self.perks.get("bounty_hp", 1.0)
        speed_scale = self.perks.get("enemy_speed", 1)
        flying = False
        if kind == "runner":
            data = (36 * hp_scale, 125 * speed_scale, 8, 10, (255, 203, 102), 0, 0, 0)
        elif kind == "brute":
            data = (125 * hp_scale, 55 * speed_scale, 18, 18, (255, 115, 90), 5 + self.wave * 0.3, 0, 0)
        elif kind == "shield":
            data = (82 * hp_scale, 72 * speed_scale, 16, 15, (125, 170, 255), 1, 55 * hp_scale, 0)
        elif kind == "splitter":
            data = (72 * hp_scale, 78 * speed_scale, 13, 14, (210, 130, 255), 1, 0, 3)
        elif kind == "armored":
            data = (95 * hp_scale, 62 * speed_scale, 14, 16, (140, 155, 175), 8 + self.wave * 0.4, 0, 0)
        elif kind == "healer":
            data = (58 * hp_scale, 68 * speed_scale, 12, 13, (100, 255, 160), 0, 0, 0)
        elif kind == "swarm":
            data = (22 * hp_scale, 148 * speed_scale, 5, 7, (255, 170, 220), 0, 0, 0)
        elif kind == "phase":
            data = (66 * hp_scale, 118 * speed_scale, 18, 12, (135, 215, 255), 2 + self.wave * 0.12, 24 * hp_scale, 0)
        elif kind == "boss":
            boss_hp_scale = self.perks.get("enemy_hp", 1)
            data = (
                680 * (1 + self.wave * 0.18) * boss_hp_scale,
                42 * speed_scale,
                130,
                32,
                (255, 57, 93),
                9 + self.wave * 0.5,
                180 * boss_hp_scale,
                0,
            )
        elif kind == "airborne":
            data = (48 * hp_scale, 130 * speed_scale, 12, 10, (200, 220, 255), 0, 0, 0)
            flying = True
        elif kind == "berserker":
            data = (90 * hp_scale, 70 * speed_scale, 16, 16, (255, 80, 80), 2, 0, 0)
        elif kind == "shielder":
            data = (70 * hp_scale, 60 * speed_scale, 14, 14, (0, 200, 255), 1, 40 * hp_scale, 0)
        else:
            data = (54 * hp_scale, 82 * speed_scale, 10, 13, (118, 255, 160), 0, 0, 0)

        e = Enemy(kind, data[0], data[1], data[2], data[3], data[4], data[5], data[6], data[7],
                  enemy_id=self.enemy_id, elite=elite, flying=flying)
        e.reward = int(e.reward * self.perks.get("bounty_gold", 1.0))
        if kind == "boss":
            e.boss_variant = self._boss_variant()
        if kind != "boss":
            if "surge" in self.wave_modifiers:
                e.speed *= 1.12
                e.reward = int(e.reward * 1.08)
            if "fortified" in self.wave_modifiers:
                e.hp *= 1.18
                e.max_hp = e.hp
                e.armor += 2
                e.shield += e.max_hp * 0.08
                e.reward = int(e.reward * 1.14)
                e.properties.add("Armored")
            if "phase" in self.wave_modifiers and self.wave >= 12 and random.random() < 0.25:
                e.properties.add("Holographic")
        if elite:
            e.elite = True
            e.hp *= 2.2
            e.max_hp = e.hp
            e.reward = int(e.reward * 2.5)
            e.armor += 2
            e.properties.add("Regenerative")
        if kind == "armored":
            e.properties.add("Armored")
        elif kind == "healer":
            e.properties.add("Regenerative")
        elif kind == "shield":
            e.properties.add("EnergyDrain")
        elif kind == "phase":
            e.properties.update({"Camo", "Holographic"})
        if kind not in {"boss", "phase"}:
            if self.wave >= 4 and random.random() < min(0.22, 0.04 + self.wave * 0.01):
                e.properties.add("Camo")
            if self.wave >= 8 and random.random() < 0.08:
                e.properties.add("Regenerative")
            if self.wave >= 10 and random.random() < 0.06:
                e.properties.add("EnergyDrain")
        e.base_speed = e.speed
        self.enemy_id += 1
        return e

    def open_cards(self, summary: str = "") -> None:
        if getattr(self, "skip_cards", False):
            self.start_wave()
            return
        self.perks["leak_guard"] = 0
        rng = self.daily_rng_card if getattr(self, "game_mode", "normal") == "daily" else None
        self.cards = generate_daily_cards(set(self.owned_card_keys), rng, count=3) if rng else roll_cards(3, set(self.owned_card_keys))
        self.state = "cards"
        self.last_wave_summary = summary
        self.notice = summary or "Choose one upgrade card."

    def apply_card(self, card: Card) -> None:
        apply_card_effect(card.key, self.perks, self)
        if card.key == "rocket" and self.perks.get("poison_power", 1) > 1.1:
            self.perks["toxic_rockets"] = 1.0
        self.owned_card_keys.append(card.key)
        self.state = "playing"
        self.cards.clear()
        self.notice = f"Card installed: {card.title}"
        self.audio.play("card")
        self.shockwaves.append(Shockwave(FIELD_W / 2, HEIGHT / 2, 40, card.color, growth=430, life=0.7, max_life=0.7))
        self.start_wave()

    # ---------- core update ----------
    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000
            dt = min(dt, 1 / 35)
            if dt > 0:
                current_fps = 1.0 / dt
                self.fps_smooth = self.fps_smooth * 0.92 + current_fps * 0.08
                frame_ms = dt * 1000.0
                self.frame_ms_smooth = self.frame_ms_smooth * 0.92 + frame_ms * 0.08
                self.frame_ms_peak = max(frame_ms, self.frame_ms_peak * 0.985)
            self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()

    def handle_events(self) -> None:
        mouse = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.on_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self.on_left_click(mouse)
                elif event.button == 2 and self.state == "playing":
                    self.trigger_orbital(mouse)
                elif event.button == 3:
                    self.selected_pad = self.find_pad(mouse)
                    self.try_upgrade_selected()
            elif event.type == pygame.MOUSEWHEEL and self.state == "playing":
                self.cycle_tower(event.y)
            elif event.type == pygame.JOYBUTTONDOWN:
                self.on_joystick_button(event.button)
            elif event.type == pygame.JOYAXISMOTION:
                self.on_joystick_axis(event.axis, event.value)

    def on_key(self, key: int) -> None:
        if self.state == "menu":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.restart_run(False)
            elif key == pygame.K_s:
                self.state = "settings"
            elif key == pygame.K_h:
                self.state = "hangar"
            elif key == pygame.K_a:
                self.state = "achievements"
            elif key in (pygame.K_LEFT, pygame.K_q):
                self._cycle_difficulty(-1)
            elif key in (pygame.K_RIGHT, pygame.K_e):
                self._cycle_difficulty(1)
            elif key == pygame.K_m:
                self._cycle_mode(1)
            elif key == pygame.K_p:
                self.open_support_page()
            return
        if self.state == "hangar":
            if key == pygame.K_ESCAPE:
                self.state = "menu"
            elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
                idx = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6].index(key)
                if idx < len(META_UPGRADES):
                    self.buy_upgrade(META_UPGRADES[idx].id)
            return
        if self.state == "achievements":
            if key == pygame.K_ESCAPE:
                self.state = "menu"
            return
        if self.state == "settings":
            if key == pygame.K_ESCAPE:
                self.state = "menu"
            elif key == pygame.K_1:
                self.settings["screen_shake"] = not self.settings.get("screen_shake", True)
                self.save()
            elif key == pygame.K_2:
                self.settings["particles"] = not self.settings.get("particles", True)
                self.save()
            elif key == pygame.K_3:
                self.settings["sound"] = not self.settings.get("sound", True)
                self.audio.set_enabled(self.settings["sound"])
                self.save()
            elif key == pygame.K_4:
                self.settings["performance_mode"] = not self.settings.get("performance_mode", False)
                self.save()
            elif key == pygame.K_5:
                self.settings["show_fps"] = not self.settings.get("show_fps", True)
                self.save()
            elif key == pygame.K_6:
                qualities = ["medium", "ultra", "psycho", "low"]
                current = self.settings.get("graphics_quality", "psycho")
                self.settings["graphics_quality"] = qualities[(qualities.index(current) + 1) % len(qualities)] if current in qualities else "psycho"
                self.save()
            elif key == pygame.K_7:
                self.settings["bloom"] = not self.settings.get("bloom", True)
                self.save()
            elif key == pygame.K_8:
                self.settings["fog"] = not self.settings.get("fog", True)
                self.save()
            elif key == pygame.K_9:
                self.settings["chromatic"] = not self.settings.get("chromatic", True)
                self.save()
            return
        if self.state == "victory":
            if key == pygame.K_r:
                self.restart_run(False)
            if key == pygame.K_ESCAPE:
                self.restart_run(True)
            return
        if self.state == "game_over":
            if key == pygame.K_r:
                self.restart_run(False)
            if key == pygame.K_ESCAPE:
                self.restart_run(True)
            return
        if self.state == "cards":
            if key in (pygame.K_1, pygame.K_KP1) and len(self.cards) > 0:
                self.apply_card(self.cards[0])
            elif key in (pygame.K_2, pygame.K_KP2) and len(self.cards) > 1:
                self.apply_card(self.cards[1])
            elif key in (pygame.K_3, pygame.K_KP3) and len(self.cards) > 2:
                self.apply_card(self.cards[2])
            return
        if self.state == "crosspath":
            if key == pygame.K_a:
                self.apply_crosspath_choice("A")
            elif key == pygame.K_b:
                self.apply_crosspath_choice("B")
            elif key == pygame.K_ESCAPE:
                self.state = "playing"
                self.notice = "Specialisation postponed."
            return
        if self.state == "paused":
            if key in (pygame.K_ESCAPE, pygame.K_p):
                self.state = "playing"
            return
        if self.state != "playing":
            return
        if key in (pygame.K_ESCAPE, pygame.K_p):
            self.state = "paused"
        elif key == pygame.K_TAB:
            self.selected_pad = None
        elif key == pygame.K_SPACE and self.state == "playing":
            if not self.spawn_queue and len(self.enemies_group) == 0:
                self.wave_break = 0
        elif key == pygame.K_q:
            self.cycle_tower(-1)
        elif key == pygame.K_e:
            self.cycle_tower(1)
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0):
            slots = {
                pygame.K_1: "blaster",
                pygame.K_2: "sniper",
                pygame.K_3: "cryo",
                pygame.K_4: "rocket",
                pygame.K_5: "tesla",
                pygame.K_6: "laser",
                pygame.K_7: "drone",
                pygame.K_8: "scanner",
                pygame.K_9: "mortar",
                pygame.K_0: "support",
            }
            if key in slots:
                self.selected_tower = slots[key]
                self.notice = f"Selected {TOWERS[self.selected_tower]['name']}. Click a pad to build."
        elif key == pygame.K_z:
            self.player.weapon = "rifle"
        elif key == pygame.K_x:
            self.player.weapon = "venom"
        elif key == pygame.K_c:
            self.player.weapon = "shotgun"
        elif key == pygame.K_b:
            self.player.weapon = "railgun"
        elif key == pygame.K_t and self.state == "playing":
            self.trigger_overclock()
        elif key == pygame.K_g and self.state == "playing":
            self.trigger_gold_rush()
        elif key == pygame.K_r and self.state == "playing":
            self.try_sell_selected()
        elif key == pygame.K_v and self.state == "playing":
            self.trigger_orbital(pygame.mouse.get_pos())
        elif key == pygame.K_f and self.state == "playing":
            self.trigger_blocker(pygame.mouse.get_pos())

    def on_joystick_button(self, button: int) -> None:
        if self.state == "playing":
            if button == 0:  # A
                mouse = pygame.mouse.get_pos()
                shots = self.player.fire(mouse, self.perks)
                if shots:
                    self.projectiles_group.add(*shots)
                    w = WEAPONS[self.player.weapon]
                    self.muzzle_flashes.append(MuzzleFlash(self.player.x, self.player.y, self.player.angle, w["color"]))
                    self.neon_fx.small_kick()
                    self.audio.play_weapon(self.player.weapon)
                    if self.settings.get("screen_shake", True):
                        self.screen_shake = max(self.screen_shake, 0.025 if self.player.weapon == "rifle" else 0.045)
            elif button == 1:  # B
                # Build tower on nearest pad
                pad = self.find_pad(pygame.mouse.get_pos())
                if pad is not None:
                    if pad in self.occupied:
                        self.selected_pad = pad
                    else:
                        self.try_build(pad)

    def on_joystick_axis(self, axis: int, value: float) -> None:
        if abs(value) < 0.1:
            value = 0.0
        if axis == 0:
            self.player.move_x = value
        elif axis == 1:
            self.player.move_y = value

    def cycle_tower(self, direction: int) -> None:
        keys = list(TOWERS.keys())
        i = keys.index(self.selected_tower)
        self.selected_tower = keys[(i + direction) % len(keys)]
        self.notice = f"Selected {TOWERS[self.selected_tower]['name']}."

    def trigger_overclock(self) -> None:
        if self.player.overclock_cd > 0:
            self.notice = f"Overclock cooldown: {self.player.overclock_cd:.0f}s"
            return
        best: Tower | None = None
        best_d = 151.0
        for t in self.towers_group:
            d = dist((self.player.x, self.player.y), (t.x, t.y))
            if d < best_d:
                best_d = d
                best = t
        if best is None:
            self.notice = "No tower in range for Overclock."
            return
        best.overclock_timer = 5.0
        best.overclock_penalty = 0.0
        self.player.overclock_cd = self.player.OVERCLOCK_COOLDOWN
        self.audio.play("overclock")
        self.neon_fx.kick(0.4)
        if self.settings.get("screen_shake", True):
            self.screen_shake = max(self.screen_shake, 0.12)
        self.burst(best.x, best.y, (255, 220, 60), 18, 220)
        self.notice = f"Overclock: {TOWERS[best.kind]['name']} boosted!"

    def trigger_gold_rush(self) -> None:
        if getattr(self, "deflation_mode", False):
            self.notice = "Gold Rush disabled in Deflation."
            return
        if self.player.activate_gold_rush():
            self.audio.play("gold_rush")
            self.neon_fx.small_kick()
            self.notice = "GOLD RUSH active! Damage = Gold for 6s."
        else:
            cd = self.player.gold_rush_cd
            self.notice = f"Gold Rush cooling down: {cd:.0f}s"

    def _trigger_plate(self, plate: PressurePlate) -> None:
        if plate.trigger_kind == "mine":
            self.explosion(plate.x, plate.y, 92, 95 + self.wave * 6, COLORS["orange"], source_kind="rocket")
            self.notice = "Pressure mine detonated."
        else:
            y = plate.y
            self.beams.append(((0, y), (FIELD_W, y), COLORS["gold"], 0.18))
            for enemy in self.enemies_group:
                if abs(enemy.y - y) <= enemy.radius + 18:
                    dmg = self.damage_enemy(enemy, 72 + self.wave * 5, "laser", tower_source=True)
                    self.on_damage(enemy, dmg, COLORS["gold"], spark=True)
                    enemy.apply_slow(0.72, 0.55)
            self.notice = "Pressure laser fired."
        self.audio.play("explosion" if plate.trigger_kind == "mine" else "laser_tick")
        self.neon_fx.small_kick()
        if self.settings.get("screen_shake", True):
            self.screen_shake = max(self.screen_shake, 0.16)

    def cycle_target_mode(self) -> None:
        if self.selected_pad is None:
            self.notice = "Select a tower first."
            return
        tower = next((t for t in self.towers_group if t.pad_index == self.selected_pad), None)
        if tower is None:
            self.notice = "Select a tower first."
            return
        modes = ["first", "strong", "last", "near"]
        idx = modes.index(tower.target_mode) if tower.target_mode in modes else 0
        tower.target_mode = modes[(idx + 1) % len(modes)]
        self.notice = f"{TOWERS[tower.kind]['name']} target: {tower.target_mode.upper()}."

    def open_crosspath(self, tower: Tower) -> None:
        self.crosspath_tower = tower
        self.state = "crosspath"
        self.notice = f"Choose a specialisation for {TOWERS[tower.kind]['name']}."

    def apply_crosspath_choice(self, branch: str) -> None:
        tower = self.crosspath_tower
        if tower is None:
            self.state = "playing"
            return
        tower.apply_crosspath(branch)
        self.crosspath_tower = None
        self.state = "playing"
        self.audio.play("upgrade_hum")
        self.neon_fx.kick(0.55)
        self.burst(tower.x, tower.y, TOWERS[tower.kind]["accent"], 22, 230)
        self.notice = f"{TOWERS[tower.kind]['name']} specialised: {tower.spec_name}."

    def crosspath_rects(self) -> tuple[pygame.Rect, pygame.Rect]:
        panel_w, panel_h = 680, 310
        btn_w, btn_h, gap = 280, 180, 32
        px = FIELD_W // 2 - panel_w // 2
        py = HEIGHT // 2 - panel_h // 2
        ax = px + (panel_w - btn_w * 2 - gap) // 2
        bx = ax + btn_w + gap
        by = py + 96
        return pygame.Rect(ax, by, btn_w, btn_h), pygame.Rect(bx, by, btn_w, btn_h)

    def center_button_rect(self, y: int) -> pygame.Rect:
        w, h = 470, 68
        area_w = WIDTH if self.state == "settings" else FIELD_W
        return pygame.Rect(area_w // 2 - w // 2, y, w, h)

    def handle_menu_click(self, mouse: tuple[int, int]) -> None:
        if self.center_button_rect(280).collidepoint(mouse):
            self.restart_run(False)
        elif self.center_button_rect(355).collidepoint(mouse):
            rect = self.center_button_rect(355)
            self._cycle_difficulty(-1 if mouse[0] < rect.centerx else 1)
        elif self.center_button_rect(430).collidepoint(mouse):
            self.state = "hangar"
            self.audio.play("ui")
        elif self.center_button_rect(505).collidepoint(mouse):
            self.state = "achievements"
            self.audio.play("ui")
        elif self.center_button_rect(580).collidepoint(mouse):
            self.state = "settings"
            self.audio.play("ui")
        else:
            self.notice = "Choose a menu option."

    def on_left_click(self, mouse: tuple[int, int]) -> None:
        if self.state == "menu":
            self.handle_menu_click(mouse)
            return
        if self.state == "cards":
            for idx, rect in enumerate(self.card_rects()):
                if rect.collidepoint(mouse) and idx < len(self.cards):
                    self.apply_card(self.cards[idx])
                    return
        if self.state == "crosspath":
            rect_a, rect_b = self.crosspath_rects()
            if rect_a.collidepoint(mouse):
                self.apply_crosspath_choice("A")
            elif rect_b.collidepoint(mouse):
                self.apply_crosspath_choice("B")
            return
        if self.state != "playing":
            return
        if mouse[0] < FIELD_W:
            pad = self.find_pad(mouse)
            if pad is not None:
                if pad in self.occupied:
                    self.selected_pad = pad
                else:
                    self.try_build(pad)
            else:
                shots = self.player.fire(mouse, self.perks)
                if shots:
                    self.projectiles_group.add(*shots)
                    w = WEAPONS[self.player.weapon]
                    self.muzzle_flashes.append(MuzzleFlash(self.player.x, self.player.y, self.player.angle, w["color"]))
                    self.audio.play_weapon(self.player.weapon)
                    self.neon_fx.small_kick()
                    if self.settings.get("screen_shake", True):
                        self.screen_shake = max(self.screen_shake, 0.035 if self.player.weapon == "rifle" else 0.06)
        else:
            if getattr(self, "ui_target_rect", None) and self.ui_target_rect.collidepoint(mouse):
                self.cycle_target_mode()
            elif getattr(self, "ui_upgrade_rect", None) and self.ui_upgrade_rect.collidepoint(mouse):
                self.try_upgrade_selected()
            elif getattr(self, "ui_sell_rect", None) and self.ui_sell_rect.collidepoint(mouse):
                self.try_sell_selected()

    def _damage_mult(self, enemy: Enemy | None = None) -> float:
        m = 1.0
        if self.perks.get("last_stand") and self.base_hp <= 5:
            m *= 1.25
        if enemy:
            if enemy.kind == "swarm":
                m *= self.perks.get("swarm_bane", 1.0)
            if enemy.kind == "boss":
                m *= self.perks.get("boss_damage", 1.0)
            if enemy.kind == "phase":
                m *= self.perks.get("phase_damage", 1.0)
            if enemy.flying:
                m *= self.perks.get("air_damage", 1.0)
            # berserker rage: enemies below 30% HP take more damage
            if self.perks.get("berserker_rage", 1.0) > 1.0 and enemy.hp / enemy.max_hp < 0.3:
                m *= self.perks.get("berserker_rage", 1.0)
        return m

    def update(self, dt: float) -> None:
        if self.state == "menu":
            self._update_menu_stars(dt)
            self.update_fx(dt)
            return
        if self.state == "crosspath":
            self.update_fx(dt)
            return
        if self.state not in ("playing",):
            self.update_fx(dt)
            self.achievement_toast = [(t, l - dt) for t, l in self.achievement_toast if l - dt > 0]
            return
        self.run_time += dt
        # Update weather
        self.weather.update(dt)
        # Update daily quests
        self.daily_quests.update(dt, self)

        if self.kill_chain_timer > 0:
            self.kill_chain_timer -= dt
            if self.kill_chain_timer <= 0:
                self.kill_chain = 0
                self.kill_chain_timer = 0.0
        if self.settings.get("screen_shake", True):
            self.screen_shake = max(0, self.screen_shake - dt)
        else:
            self.screen_shake = 0
        keys = pygame.key.get_pressed()
        mouse = pygame.mouse.get_pos()
        self.player.update(dt, keys, mouse, self.perks)
        if pygame.mouse.get_pressed()[0] and mouse[0] < FIELD_W and self.find_pad(mouse) is None:
            shots = self.player.fire(mouse, self.perks)
            if shots:
                self.projectiles_group.add(*shots)
                w = WEAPONS[self.player.weapon]
                self.muzzle_flashes.append(MuzzleFlash(self.player.x, self.player.y, self.player.angle, w["color"]))
                self.neon_fx.small_kick()
                self.audio.play_weapon(self.player.weapon)
                if self.settings.get("screen_shake", True):
                    self.screen_shake = max(self.screen_shake, 0.025 if self.player.weapon == "rifle" else 0.045)
        # Resource Extractor passive
        if self.perks.get("resource_extractor", 0):
            self.resource_extractor_timer += dt
            if self.resource_extractor_timer >= 3.0:
                self.resource_extractor_timer -= 3.0
                self.gold += 1
                self.daily_quests.track_event("gold_collected", 1)
                self.texts.append(FloatingText(PATH_POINTS[-1][0], PATH_POINTS[-1][1] - 20,
                                               "+$1", COLORS["gold"], life=0.6, max_life=0.6))
        # Pressure plates
        for plate in self.pressure_plates:
            plate.update(dt)
            if plate.try_activate(self.player.x, self.player.y):
                self._trigger_plate(plate)
        self.update_waves(dt)
        self.towers_group.update(dt)
        self.update_towers(dt)
        self.update_projectiles(dt)
        self.update_enemies(dt)
        self.update_fx(dt)
        if self.base_hp <= 0:
            self.finish_game()

    def update_waves(self, dt: float) -> None:
        if self.spawn_queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                kind = self.spawn_queue.pop(0)
                if kind == "swarm":
                    for _ in range(3):
                        e = self.enemy_factory("swarm")
                        e.x += random.uniform(-12, 12)
                        e.y += random.uniform(-12, 12)
                        self.enemies_group.add(e)
                else:
                    elite_chance = 0.12 + self.wave * 0.008
                    if "elite" in self.wave_modifiers:
                        elite_chance += 0.12
                    if self.difficulty == "nightmare":
                        elite_chance += 0.04
                    elite = self.wave >= 4 and random.random() < min(0.45, elite_chance)
                    self.enemies_group.add(self.enemy_factory(kind, elite=elite))
                self.spawn_timer = max(0.18, 0.64 - self.wave * 0.018)
        elif len(self.enemies_group) == 0:
            self.wave_break -= dt
            if self.wave_break <= 0:
                perfect_wave = not self.wave_leaked
                if perfect_wave:
                    self.wave_no_leak = True
                    self.flawless_streak += 1
                else:
                    self.flawless_streak = 0
                if check_mode_victory(self):
                    if getattr(self, "game_mode", "normal") == "daily":
                        save_daily_result(self.score, self.wave)
                    self.finish_victory()
                    return
                if self.wave > 0:
                    no_income = getattr(self, "deflation_mode", False)
                    bonus = 0 if no_income else 35 + self.wave * 7 + int(self.perks.get("interest_bonus", 0))
                    if bonus > 0:
                        self.gold += bonus
                        self.daily_quests.track_event("gold_collected", bonus)
                    summary = f"Wave {self.wave} cleared: +${bonus}"
                    if perfect_wave:
                        perfect_bonus = 0 if no_income else 12 + self.wave * 3 + min(30, self.flawless_streak * 5)
                        if perfect_bonus > 0:
                            self.gold += perfect_bonus
                            self.daily_quests.track_event("gold_collected", perfect_bonus)
                            self.score += int(perfect_bonus * 4 * self.perks.get("score_mult", 1))
                        repaired = False
                        if self.flawless_streak % 2 == 0 and self.base_hp < self.max_base_hp:
                            self.base_hp += 1
                            repaired = True
                        repair_text = " +1 base" if repaired else ""
                        summary = f"Perfect W{self.wave}: +${bonus + perfect_bonus}, streak {self.flawless_streak}{repair_text}"
                        self.wave_banners.append(WaveBanner("PERFECT WAVE", summary, COLORS["green"], life=2.2, max_life=2.2))
                        self._grant_achievements()
                    if self.perks.get("gold_rush_waves", 0) > 0:
                        self.perks["gold_rush_waves"] -= 1
                    if getattr(self, "skip_cards", False):
                        self.last_wave_summary = summary
                        self.notice = summary
                        self.start_wave()
                    else:
                        self.open_cards(summary)
                else:
                    self.start_wave()

    def update_towers(self, dt: float) -> None:
        expired = [k for k, t in self.disabled_towers.items() if t <= 0]
        for k in expired:
            del self.disabled_towers[k]
        for pad, t in list(self.disabled_towers.items()):
            self.disabled_towers[pad] = t - dt
        self.update_scanners()
        for tower in self.towers_group:
            if tower.pad_index in self.disabled_towers:
                continue
            stats = tower.stats(self.perks)
            if tower.kind == "scanner":
                continue
            target = tower.find_target(self.enemies_group, stats["range"], camo_detect=bool(self.perks.get("camo_detect", 0)))
            if target:
                tower.angle = math.atan2(target.y - tower.y, target.x - tower.x)
            if target and tower.cooldown <= 0:
                tower.cooldown = stats["cooldown"]
                self.tower_fire(tower, target, stats)

    def update_scanners(self) -> None:
        for e in self.enemies_group:
            if self.perks.get("camo_detect", 0):
                e.detected = True
                continue
            e.detected = False
        for tower in self.towers_group:
            if tower.kind != "scanner" or tower.pad_index in self.disabled_towers:
                continue
            stats = tower.stats(self.perks)
            reveal_range = stats["range"] * (1.4 if tower.path_a >= 1 else 1.0)
            for e in self.enemies_group:
                if dist((tower.x, tower.y), (e.x, e.y)) <= reveal_range:
                    e.detected = True
                    if tower.path_b >= 1:
                        e.apply_slow(0.8, 0.25)

    def damage_enemy(self, enemy: Enemy, amount: float, source_kind: str,
                     ignore_armor: bool = False, armor_pierce: float = 0.0,
                     tower_source: bool = False) -> float:
        if tower_source and "Armored" in enemy.properties:
            amount *= self.perks.get("tower_vs_armored", 1.0)
        if self.perks.get("emp_surge", 0) and source_kind in {"laser", "tesla"}:
            source_kind = source_kind + "_emp"
        # Shield breaker card
        if self.perks.get("shield_breaker", 1.0) > 1.0 and enemy.shield > 0:
            amount *= self.perks.get("shield_breaker", 1.0)
        return enemy.apply_damage(amount, ignore_armor=ignore_armor, source_kind=source_kind, armor_pierce=armor_pierce)

    def projectile_source_kind(self, projectile: Projectile) -> str:
        if projectile.kind == "rail" or projectile.source == "sniper":
            return "railgun"
        if projectile.source != "player":
            return projectile.source
        return projectile.kind

    def tower_fire(self, tower: Tower, target: Enemy, stats: dict[str, float]) -> None:
        data = TOWERS[tower.kind]
        self.audio.play_tower(tower.kind)
        nearby = tower_kinds_near(self.towers_group, tower)
        a = tower.angle
        vx, vy = math.cos(a), math.sin(a)
        tower_mult = sniper_bonus_vs_slow(nearby, target) * self.perks.get("synergy_cryo_sniper", 1.0)
        target_mult = tower_mult * self._damage_mult(target)
        if tower.kind == "tesla":
            self.tesla_hit(tower, target, stats, tower_mult)
        elif tower.kind == "laser":
            dmg = self.damage_enemy(target, stats["damage"] * target_mult, "laser", tower_source=True)
            self.on_damage(target, dmg, data["accent"], spark=True)
            self.beams.append(((tower.x, tower.y), (target.x, target.y), data["accent"], 0.08))
        elif tower.kind == "drone":
            chain = max(1, int(stats["chain"]))
            arc_range = 128 if drone_tesla_active(nearby) else 98
            ignore_armor = drone_laser_active(nearby)
            hit_damage = stats["damage"] * tower_mult * self.perks.get("drone_damage", 1.0)
            if ignore_armor:
                hit_damage *= 1.18
            used: set[int] = set()
            current: Enemy | None = target
            points = [(tower.x, tower.y)]
            for hop in range(chain):
                if current is None:
                    break
                used.add(current.enemy_id)
                dmg = self.damage_enemy(
                    current,
                    hit_damage * (0.9 ** hop) * self._damage_mult(current),
                    "drone",
                    ignore_armor=ignore_armor,
                    tower_source=True,
                )
                if drone_tesla_active(nearby):
                    current.apply_slow(0.82, 0.65)
                self.on_damage(current, dmg, data["accent"], spark=True)
                points.append((current.x, current.y))
                candidates = [
                    e for e in self.enemies_group
                    if e.enemy_id not in used and dist((current.x, current.y), (e.x, e.y)) <= arc_range
                ]
                current = max(candidates, key=lambda e: e.progress) if candidates else None
            if len(points) > 1:
                self.lightning.append((points, data["accent"], 0.14))
        elif tower.kind == "mortar":
            # Mortar fires a high-damage projectile with splash
            p = Projectile(tower.x + vx * 22, tower.y + vy * 22, vx * 420, vy * 420,
                           stats["damage"] * target_mult, data["accent"],
                           radius=7, kind="rocket", source=tower.kind,
                           splash=stats["splash"], pierce=0)
            self.projectiles_group.add(p)
        elif tower.kind == "support":
            # Support drone boosts nearby towers
            for other in self.towers_group:
                if other == tower:
                    continue
                if dist((tower.x, tower.y), (other.x, other.y)) <= stats["range"]:
                    other.damage_boost = 1.0 + (tower.level * 0.05) * self.perks.get("support_network", 1.0)
        else:
            speed = 950 if tower.kind == "sniper" else 520 if tower.kind == "rocket" else 760
            kind = "rail" if tower.kind == "sniper" else "rocket" if tower.kind == "rocket" else tower.kind
            p = Projectile(tower.x + vx * 22, tower.y + vy * 22, vx * speed, vy * speed,
                           stats["damage"] * tower_mult, data["accent"],
                           radius=5 if tower.kind != "rocket" else 7, kind=kind, source=tower.kind,
                           splash=stats["splash"], pierce=int(stats.get("pierce", 0)))
            if tower.kind == "cryo":
                p.slow = stats["slow"]
                p.slow_time = stats["slow_time"]
            if tower.kind == "blaster" and blaster_cryo_active(nearby):
                p.slow = min(p.slow, 0.72)
                p.slow_time = max(p.slow_time, 0.8)
                p.color = mix(p.color, (185, 255, 247), 0.4)
            if tower.kind == "rocket" and rocket_cryo_active(nearby):
                p.slow = 0.65
                p.slow_time = 1.2
            if tower.kind == "rocket" and self.perks.get("toxic_rockets", 0) > 0:
                p.poison = 8 * self.perks.get("poison_power", 1)
            self.projectiles_group.add(p)
            if tower.kind == "blaster" and self.perks.get("blaster_double", 0) > 0:
                p2 = Projectile(tower.x + vx * 18, tower.y + vy * 18, vx * speed * 0.98, vy * speed * 0.98,
                                stats["damage"] * tower_mult * 0.85, data["accent"], radius=4, kind=kind,
                                source=tower.kind, splash=0)
                self.projectiles_group.add(p2)
            # Mortar barrage card: extra projectile
            if tower.kind == "mortar" and self.perks.get("mortar_barrage", 0) > 0:
                p2 = Projectile(tower.x + vx * 18, tower.y + vy * 18, vx * 400, vy * 400,
                                stats["damage"] * target_mult * 0.8, data["accent"],
                                radius=6, kind="rocket", source=tower.kind,
                                splash=stats["splash"] * 0.7)
                self.projectiles_group.add(p2)

    def tesla_hit(self, tower: Tower, target: Enemy, stats: dict[str, float], dmg_mult: float = 1.0) -> None:
        data = TOWERS[tower.kind]
        chain = int(stats["chain"])
        used = set()
        current = target
        points = [(tower.x, tower.y)]
        for _ in range(chain):
            if current is None:
                break
            used.add(current.enemy_id)
            dmg = self.damage_enemy(current, stats["damage"] * dmg_mult * self._damage_mult(current), "tesla", tower_source=True)
            self.on_damage(current, dmg, data["accent"], spark=True)
            points.append((current.x, current.y))
            nearby = [e for e in self.enemies_group if e.enemy_id not in used and dist((current.x, current.y), (e.x, e.y)) <= 110]
            current = min(nearby, key=lambda e: dist((points[-1][0], points[-1][1]), (e.x, e.y))) if nearby else None
        self.lightning.append((points, data["accent"], 0.12))

    def update_projectiles(self, dt: float) -> None:
        alive: list[Projectile] = []
        for p in self.projectiles_group:
            if not p.update(dt):
                continue
            hit = None
            for e in self.enemies_group:
                if e.enemy_id in p.hits:
                    continue
                if not e.is_targetable(bool(self.perks.get("camo_detect", 0))):
                    continue
                if dist((p.x, p.y), (e.x, e.y)) <= e.radius + p.radius:
                    hit = e
                    break
            if hit:
                if p.splash > 0:
                    self.explosion(p.x, p.y, p.splash, p.damage, p.color, slow=p.slow if p.slow_time > 0 else 0,
                                   slow_time=p.slow_time, poison=p.poison,
                                   source_kind=self.projectile_source_kind(p), tower_source=p.source != "player",
                                   armor_pierce=p.armor_pierce)
                else:
                    damage = p.damage * self._damage_mult(hit)
                    source_kind = self.projectile_source_kind(p)
                    dmg = self.damage_enemy(
                        hit,
                        damage,
                        source_kind,
                        ignore_armor=p.kind == "rail",
                        armor_pierce=p.armor_pierce,
                        tower_source=p.source != "player",
                    )
                    if p.slow_time > 0:
                        hit.apply_slow(p.slow, p.slow_time)
                    if p.poison > 0:
                        hit.apply_poison(p.poison, 3.0)
                    self.on_damage(hit, dmg, p.color, spark=True)
                p.pierce -= 1
                p.hits.add(hit.enemy_id)
                if p.pierce >= 0:
                    alive.append(p)
            else:
                alive.append(p)
        self.projectiles_group = pygame.sprite.Group(alive[-self._effects_budget()["projectiles"]:])

    def update_enemies(self, dt: float) -> None:
        self._update_healers(dt)
        self.blockers = [b for b in self.blockers if not b.update(dt)]

        alive: list[Enemy] = []
        for e in self.enemies_group:
            if e.kind == "boss":
                self._update_boss(e, dt)

            blocked = False
            for b in self.blockers:
                if dist((e.x, e.y), (b.x, b.y)) < e.radius + b.radius:
                    blocked = True
                    b.hp -= e.hp * 0.25 * dt
                    break

            if blocked:
                e.hit_flash = max(0, e.hit_flash - dt)
                if e.slow_timer > 0:
                    e.slow_timer -= dt
                    if e.slow_timer <= 0:
                        e.slow_factor = 1
                if e.poison_timer > 0:
                    e.poison_timer -= dt
                    e.hp -= e.poison_dps * dt
                    if e.poison_timer <= 0:
                        e.poison_dps = 0
                leaked = False
            else:
                leaked = e.update(dt)

            if e.hp <= 0:
                self.kill_enemy(e)
                continue
            if leaked:
                self.wave_leaked = True
                leak_dmg = 3 if e.kind == "boss" else 1
                guard = self.perks.get("leak_guard", 0)
                if guard > 0:
                    leak_dmg = max(1, int(leak_dmg * guard))
                # Reflective shield: reflect damage back
                if self.perks.get("reflective_shield", 0) > 0:
                    reflect = leak_dmg * self.perks["reflective_shield"]
                    e.hp -= reflect
                    if e.hp <= 0:
                        self.kill_enemy(e)
                        continue
                self.base_hp -= leak_dmg
                self.audio.play("hurt")
                if self.settings.get("screen_shake", True):
                    self.screen_shake = 0.3
                self.burst(e.x, e.y, COLORS["red"], 14, 155)
                continue
            alive.append(e)
        self.enemies_group = pygame.sprite.Group(alive)
        self._update_danger_zones(dt)

    def _update_healers(self, dt: float) -> None:
        for e in self.enemies_group:
            if e.kind != "healer":
                continue
            e.heal_pulse = max(0, e.heal_pulse - dt)
            if e.heal_pulse > 0:
                continue
            e.heal_pulse = 1.4
            for other in self.enemies_group:
                if other.enemy_id == e.enemy_id or other.kind == "boss":
                    continue
                if dist((e.x, e.y), (other.x, other.y)) <= 90:
                    heal = other.max_hp * 0.04
                    other.hp = min(other.max_hp, other.hp + heal)
                    if self.settings.get("particles", True):
                        self.particles_group.add(Particle(other.x, other.y - 8, 0, -40, (120, 255, 170), 3, 0.4))

    def _update_boss(self, boss: Enemy, dt: float) -> None:
        boss.boss_timer -= dt
        ratio = boss.hp / max(1, boss.max_hp)
        if boss.boss_variant == "omega" and ratio < 0.45 and not boss.enraged:
            boss.enraged = True
            boss.speed *= 1.55
            self.notice = "OMEGA enraged - speed surge!"
            if self.settings.get("screen_shake", True):
                self.screen_shake = 0.4
        if boss.boss_variant == "omega" and ratio < 0.5 and boss.boss_phase == 0:
            boss.boss_phase = 1
            for _ in range(4):
                child = self.enemy_factory("runner")
                child.x, child.y = boss.x + random.uniform(-20, 20), boss.y + random.uniform(-20, 20)
                child.path_index = boss.path_index
                self.enemies_group.add(child)
            self.notice = "OMEGA split - runners released!"
        if boss.boss_timer > 0:
            return
        if boss.boss_variant == "bulwark":
            boss.boss_timer = 2.2
            for other in self.enemies_group:
                if other.enemy_id == boss.enemy_id:
                    continue
                if dist((boss.x, boss.y), (other.x, other.y)) <= 130:
                    other.shield = min(other.max_hp * 0.35, other.shield + other.max_hp * 0.08)
        elif boss.boss_variant == "brood":
            boss.boss_timer = 3.5
            for _ in range(2):
                minion = self.enemy_factory("swarm")
                minion.x, minion.y = boss.x + random.uniform(-25, 25), boss.y + random.uniform(-25, 25)
                minion.path_index = boss.path_index
                self.enemies_group.add(minion)
        elif boss.boss_variant == "nullifier":
            boss.boss_timer = 4.0
            for tower in self.towers_group:
                if dist((boss.x, boss.y), (tower.x, tower.y)) <= 160:
                    self.disabled_towers[tower.pad_index] = 2.5
            self.notice = "NULLIFIER jamming nearby towers!"
        elif boss.boss_variant == "omega":
            boss.boss_timer = 5.0
            self.danger_zones.append(DangerZone(boss.x, boss.y, 75, 3.5, 3.5))

    def _update_danger_zones(self, dt: float) -> None:
        for zone in self.danger_zones:
            if zone.life > zone.max_life * 0.6:
                continue
            if dist((self.player.x, self.player.y), (zone.x, zone.y)) <= zone.radius * 0.7:
                zone.damage_accum += dt * 2.4
                damage = int(zone.damage_accum)
                if damage > 0:
                    zone.damage_accum -= damage
                    self.base_hp = max(0, self.base_hp - damage)
                    self.player.hp_flash = 0.1
                    self.audio.play("hurt")
                    if self.settings.get("screen_shake", True):
                        self.screen_shake = max(self.screen_shake, 0.18)
        self.danger_zones = [z for z in self.danger_zones if z.update(dt)]

    def _effects_budget(self) -> dict[str, int]:
        quality = self.settings.get("graphics_quality", "psycho")
        budget_by_quality = {
            "low": {"particles": 150, "texts": 45, "waves": 30, "muzzles": 18, "rings": 22, "projectiles": 440},
            "medium": {"particles": 240, "texts": 60, "waves": 40, "muzzles": 22, "rings": 30, "projectiles": 560},
            "ultra": {"particles": 340, "texts": 78, "waves": 50, "muzzles": 28, "rings": 38, "projectiles": 680},
            "psycho": {"particles": 430, "texts": 90, "waves": 58, "muzzles": 34, "rings": 46, "projectiles": 760},
        }
        budget = dict(budget_by_quality.get(quality, budget_by_quality["psycho"]))
        if self.settings.get("performance_mode", True):
            budget["particles"] = min(budget["particles"], 230)
            budget["texts"] = min(budget["texts"], 55)
            budget["waves"] = min(budget["waves"], 36)
            budget["muzzles"] = min(budget["muzzles"], 20)
            budget["rings"] = min(budget["rings"], 26)
            budget["projectiles"] = min(budget["projectiles"], 520)
        return budget

    def update_fx(self, dt: float) -> None:
        self.neon_fx.update(dt)
        budget = self._effects_budget()
        if self.settings.get("particles", True):
            self.particles_group.update(dt)
            # cap particles
            if len(self.particles_group) > budget["particles"]:
                for p in list(self.particles_group)[:len(self.particles_group)-budget["particles"]]:
                    self.particles_group.remove(p)
        else:
            self.particles_group.empty()
        self.texts = [t for t in self.texts if t.update(dt)][-budget["texts"]:]
        self.dmg_numbers = [d for d in self.dmg_numbers if d.update(dt)][-budget["texts"]:]
        self.shockwaves = [s for s in self.shockwaves if s.update(dt)][-budget["waves"]:]
        self.muzzle_flashes = [m for m in self.muzzle_flashes if m.update(dt)][-budget["muzzles"]:]
        self.hit_rings = [h for h in self.hit_rings if h.update(dt)][-budget["rings"]:]
        self.wave_banners = [b for b in self.wave_banners if b.update(dt)][-3:]
        self.beams = [(a, b, c, life - dt) for a, b, c, life in self.beams if life - dt > 0]
        self.lightning = [(pts, c, life - dt) for pts, c, life in self.lightning if life - dt > 0]
        if self.orbital_target:
            self.orbital_timer -= dt
            if self.orbital_timer <= 0:
                x, y = self.orbital_target
                self.explosion(x, y, 120, 230 + self.wave * 12, (255, 220, 130), ignore=True)
                self.shockwaves.append(Shockwave(x, y, 30, (255, 220, 130), growth=520, life=0.8, max_life=0.8))
                self.orbital_target = None
                self.screen_shake = 0.55
        self.orbital_cd = max(0, self.orbital_cd - dt)

    # ---------- actions ----------
    def explosion(self, x: float, y: float, radius: float, damage: float, color: tuple[int, int, int],
                  ignore: bool = False, slow: float = 0, slow_time: float = 0, poison: float = 0,
                  source_kind: str = "explosion", tower_source: bool = False, armor_pierce: float = 0.0) -> None:
        self.shockwaves.append(Shockwave(x, y, 14, color, growth=360, life=0.48, max_life=0.48))
        self.audio.play("explosion")
        self.neon_fx.kick(0.15 if radius < 100 else 0.3)
        if self.settings.get("particles", True):
            self.burst(x, y, color, 12 if self.settings.get("performance_mode", True) else 18, 260)
        for e in self.enemies_group:
            d = dist((x, y), (e.x, e.y))
            if d <= radius:
                factor = 1 - d / radius * 0.55
                scaled_damage = damage * factor * self._damage_mult(e)
                dmg = self.damage_enemy(
                    e,
                    scaled_damage,
                    source_kind,
                    ignore_armor=ignore,
                    armor_pierce=armor_pierce,
                    tower_source=tower_source,
                )
                if slow_time > 0:
                    e.apply_slow(slow, slow_time)
                if poison > 0:
                    e.apply_poison(poison, 3.0)
                self.on_damage(e, dmg, color, spark=True)

    def on_damage(self, e: Enemy, dmg: float, color: tuple[int, int, int], spark: bool = False) -> None:
        if dmg > 0:
            self.score += int(dmg * 0.18 * self.perks.get("score_mult", 1))
            self.dmg_numbers.append(spawn_damage_number(int(dmg), e.x, e.y - e.radius - 8, color))
            self.hit_rings.append(HitRing(e.x, e.y, color, radius=e.radius * 0.5))
            self.audio.play("hit")
            if self.player.gold_rush_active:
                self.gold += max(1, int(dmg * 0.04))
            if spark and self.settings.get("particles", True):
                for _ in range(2):
                    a = random.random() * math.tau
                    self.particles_group.add(Particle(
                        e.x, e.y, math.cos(a) * 110, math.sin(a) * 110, color, 2.5, 0.15,
                        kind="spark", drag=0.88,
                    ))

    def death_burst(self, x: float, y: float, color: tuple[int, int, int], big: bool = False) -> None:
        if not self.settings.get("particles", True):
            return
        count = 20 if big else 9
        if not self.settings.get("performance_mode", True):
            count = 32 if big else 16
        for _ in range(count):
            a = random.random() * math.tau
            s = random.uniform(80, 200 if big else 160)
            kind = "chunk" if random.random() < 0.35 else "dot"
            self.particles_group.add(Particle(
                x, y, math.cos(a) * s, math.sin(a) * s, color,
                random.uniform(2, 5 if big else 4), random.uniform(0.3, 0.65),
                kind=kind, drag=0.9, gravity=120 if kind == "chunk" else 0,
            ))
        self.hit_rings.append(HitRing(x, y, color, radius=6, growth=200 if big else 140, life=0.28, max_life=0.28))
        self.shockwaves.append(Shockwave(x, y, 8, color, growth=220 if big else 160, life=0.32, max_life=0.32))

    def kill_enemy(self, e: Enemy) -> None:
        self.kills += 1
        self.total_kills += 1
        self.kill_chain = self.kill_chain + 1 if self.kill_chain_timer > 0 else 1
        self.kill_chain_timer = 2.25
        if e.elite:
            self.meta["lifetime_elites"] = self.meta.get("lifetime_elites", 0) + 1
            # Elite hunter card
            if self.perks.get("elite_hunter", 0) > 0:
                self.gold += self.perks["elite_hunter"]
                self.daily_quests.track_event("gold_collected", int(self.perks["elite_hunter"]))
        if e.flying:
            self.meta["lifetime_airborne"] = self.meta.get("lifetime_airborne", 0) + 1
            self.daily_quests.track_event("flying_kills")
        no_income = getattr(self, "deflation_mode", False)
        reward = 0 if no_income else int(e.reward * self.perks.get("gold_bonus", 1))
        if self.perks.get("gold_rush_waves", 0) > 0:
            reward *= 2
        if self.kill_chain >= 6 and not no_income:
            combo_bonus = min(18, self.kill_chain // 3)
            reward += combo_bonus
            self.score += int(combo_bonus * 20 * self.perks.get("score_mult", 1))
            if self.kill_chain in (6, 10, 15) or self.kill_chain % 20 == 0:
                self.texts.append(FloatingText(e.x, e.y - e.radius - 28, f"x{self.kill_chain} COMBO +${combo_bonus}", COLORS["gold"], life=0.95, max_life=0.95))
        self.gold += reward
        if reward > 0:
            self.daily_quests.track_event("gold_collected", reward)
        self.score += int((e.max_hp + reward * 2) * self.perks.get("score_mult", 1))
        self.death_burst(e.x, e.y, e.color, big=e.kind == "boss")
        self.audio.play("boss_kill" if e.kind == "boss" else "kill")
        self.shockwaves.append(Shockwave(e.x, e.y, e.radius, e.color, growth=180, life=0.35, max_life=0.35))
        if tesla_laser_active({t.kind for t in self.towers_group}) and random.random() < 0.35 * self.perks.get("synergy_tesla_laser", 1.0):
            nearby = [
                o for o in self.enemies_group
                if o.enemy_id != e.enemy_id and o.hp > 0 and dist((e.x, e.y), (o.x, o.y)) <= 100
            ]
            if nearby:
                victim = min(nearby, key=lambda o: dist((e.x, e.y), (o.x, o.y)))
                dmg = self.damage_enemy(victim, 22 + self.wave * 2, "tesla", tower_source=True)
                self.on_damage(victim, dmg, (225, 195, 255), spark=True)
                self.lightning.append(([(e.x, e.y), (victim.x, victim.y)], (225, 195, 255), 0.1))
        if e.kind == "splitter" and e.split:
            for _ in range(e.split):
                child = self.enemy_factory("runner")
                child.x, child.y = e.x, e.y
                child.path_index = e.path_index
                child.hp *= 0.5
                child.max_hp = child.hp
                self.enemies_group.add(child)
        if e.kind == "boss":
            self.boss_kills_run += 1
            self.meta["lifetime_bosses"] = self.meta.get("lifetime_bosses", 0) + 1
            if not no_income:
                self.gold += 150
                self.daily_quests.track_event("gold_collected", 150)
            self.daily_quests.track_event("boss_kills")
            self.score += int(1200 * self.perks.get("score_mult", 1))
            self.notice = "Boss destroyed. Huge bounty secured."
            self.neon_fx.kick(2.0)
            if self.settings.get("screen_shake", True):
                self.screen_shake = 0.7
        self.daily_quests.track_event("kills")
        self._grant_achievements()

    def burst(self, x: float, y: float, color: tuple[int, int, int], count: int, speed: float) -> None:
        if not self.settings.get("particles", True):
            return
        cap = 12 if self.settings.get("performance_mode", True) else 26
        if len(self.particles_group) > self._effects_budget()["particles"] - 12:
            return
        for _ in range(min(count, cap)):
            a = random.random() * math.tau
            s = random.uniform(speed * 0.25, speed)
            self.particles_group.add(Particle(
                x, y, math.cos(a) * s, math.sin(a) * s, color,
                random.uniform(2, 4), random.uniform(0.2, 0.55), kind="dot",
            ))

    def try_build(self, pad: int) -> None:
        data = TOWERS[self.selected_tower]
        discount = 1.0 - min(0.5, self.perks.get("build_discount", 0))
        cost = int(data["cost"] * discount)
        if self.gold < cost:
            self.notice = f"Need ${cost} for {data['name']}."
            return
        x, y = self.pads[pad]
        self.gold -= cost
        if self.perks.get("build_discount", 0) > 0:
            self.perks["build_discount"] = max(0, self.perks["build_discount"] - 0.25)
        tower = Tower(x, y, self.selected_tower, pad, invested=cost)
        self.towers_group.add(tower)
        self.occupied.add(pad)
        self.selected_pad = pad
        self.burst(x, y, data["accent"], 14, 150)
        self.audio.play("build")
        self.notice = f"Built {data['name']}. Right-click or click it again to upgrade."
        self.daily_quests.track_event("builds")

    def try_upgrade_selected(self) -> None:
        if self.selected_pad is None:
            return
        tower = next((t for t in self.towers_group if t.pad_index == self.selected_pad), None)
        if tower is None:
            return
        if tower.needs_crosspath():
            self.open_crosspath(tower)
            return
        if tower.level >= 5:
            self.notice = "Tower is already max level."
            return
        cost = int(TOWERS[tower.kind]["cost"] * (0.75 + tower.level * 0.55))
        if self.gold < cost:
            self.notice = f"Need ${cost} to upgrade."
            return
        self.gold -= cost
        tower.invested += cost
        tower.level += 1
        tower.cooldown = 0
        self.burst(tower.x, tower.y, TOWERS[tower.kind]["accent"], 18, 180)
        self.audio.play("upgrade")
        self.notice = f"{TOWERS[tower.kind]['name']} upgraded to level {tower.level}."
        if tower.needs_crosspath():
            self.open_crosspath(tower)
        self.daily_quests.track_event("upgrades")

    def try_sell_selected(self) -> None:
        if self.selected_pad is None:
            self.notice = "Select a tower to sell."
            return
        tower = next((t for t in self.towers_group if t.pad_index == self.selected_pad), None)
        if tower is None:
            self.notice = "Select a tower to sell."
            return
        base_cost = TOWERS[tower.kind]["cost"]
        invested = tower.invested
        if invested <= 0:
            invested = base_cost
            for level in range(1, tower.level):
                invested += int(base_cost * (0.75 + level * 0.55))
        refund = int(invested * 0.62)
        self.gold += refund
        self.towers_group.remove(tower)
        self.occupied.discard(tower.pad_index)
        self.disabled_towers.pop(tower.pad_index, None)
        self.selected_pad = None
        self.burst(tower.x, tower.y, TOWERS[tower.kind]["accent"], 10, 120)
        self.audio.play("ui")
        self.notice = f"Sold {TOWERS[tower.kind]['name']} for ${refund}."

    def trigger_orbital(self, pos: tuple[int, int]) -> None:
        if self.orbital_cd > 0 or self.state != "playing" or pos[0] >= FIELD_W:
            return
        self.orbital_cd = 24 * self.perks.get("orbital_cd", 1)
        self.orbital_target = pos
        self.orbital_timer = 1.0
        self.orbital_strikes_run += 1
        self.meta["lifetime_orbital"] = self.meta.get("lifetime_orbital", 0) + 1
        self.daily_quests.track_event("orbital_used")
        # Air strike card: also damages flying enemies
        if self.perks.get("air_strike", 0):
            for e in self.enemies_group:
                if e.flying and dist(pos, (e.x, e.y)) <= 200:
                    dmg = 80 + self.wave * 5
                    self.damage_enemy(e, dmg, "air_strike", tower_source=True)
                    self.on_damage(e, dmg, (255, 200, 100), spark=True)
        self.notice = "Orbital strike locked."

    def trigger_blocker(self, pos: tuple[int, int]) -> None:
        if pos[0] > FIELD_W:
            return
        if self.gold >= 40:
            self.gold -= 40
            self.blockers.append(Blocker(pos[0], pos[1]))
            self.audio.play("shoot_heavy")
            self.notice = "Holographic Barricade deployed."
            self.neon_fx.small_kick()
        else:
            self.notice = "Not enough gold for Barricade ($40)."

    def find_pad(self, pos: tuple[int, int]) -> int | None:
        mx, my = pos
        if mx >= FIELD_W:
            return None
        for i, (x, y) in enumerate(self.pads):
            if abs(mx - x) <= PAD_SIZE / 2 and abs(my - y) <= PAD_SIZE / 2:
                return i
        return None

    def finish_game(self) -> None:
        self.state = "game_over"
        self._end_run(victory=False)

    def finish_victory(self) -> None:
        self.state = "victory"
        self.audio.play("victory")
        self._end_run(victory=True)

    def _end_run(self, victory: bool) -> None:
        if self.run_finalized:
            return
        self.run_finalized = True
        if self.score > self.best_score:
            self.best_score = self.score
        if self.wave > self.best_wave:
            self.best_wave = self.wave
        self.run_cores_earned = cores_for_run(self.wave, self.kills, victory, self.difficulty)
        self.meta["cores"] = self.meta.get("cores", 0) + self.run_cores_earned
        self._grant_achievements()
        self.telemetry.track("run_end", {
            "victory": bool(victory),
            "wave": int(self.wave),
            "score": int(self.score),
            "kills": int(self.kills),
            "difficulty": self.difficulty,
            "mode": self.game_mode,
        })
        self.save()

    def open_support_page(self) -> None:
        url = str(self.settings.get("support_url", "https://itch.io")).strip()
        if not url.startswith(("http://", "https://")):
            url = "https://itch.io"
        self.telemetry.track("support_cta_click", {"url": url})
        try:
            opened = webbrowser.open(url)
        except Exception:
            opened = False
        self.notice = "Support page opened in browser." if opened else "Set support URL in settings save file."

    def _grant_achievements(self) -> None:
        for ach in check_achievements(self, self.meta):
            self.achievement_toast.append((f"Achievement: {ach.title} (+{ach.reward} cores)", 4.0))
            self.audio.play("card")

    def buy_upgrade(self, upgrade_id: str) -> None:
        up = next((u for u in META_UPGRADES if u.id == upgrade_id), None)
        if up is None:
            return
        lvl = self.meta["upgrade_levels"].get(up.id, 0)
        if lvl >= up.max_level:
            self.notice = f"{up.name} is maxed."
            return
        cost = upgrade_cost(up, lvl)
        if self.meta.get("cores", 0) < cost:
            self.notice = f"Need {cost} cores."
            return
        self.meta["cores"] -= cost
        self.meta["upgrade_levels"][up.id] = lvl + 1
        self.audio.play("upgrade")
        self.save()

    def _update_menu_stars(self, dt: float) -> None:
        for s in self.menu_stars:
            s["y"] += s["spd"] * dt
            if s["y"] > HEIGHT:
                s["y"] = 0
                s["x"] = random.randint(20, FIELD_W - 20)

    # ---------- drawing ----------
    def draw(self) -> None:
        tick = pygame.time.get_ticks()
        ox = oy = 0
        if self.screen_shake > 0:
            power = self.screen_shake * 10
            ox = random.randint(int(-power), int(power))
            oy = random.randint(int(-power), int(power))
        world = self.world_buffer
        world.blit(self.background, (0, 0))
        world.blit(self.path_surface, (0, 0))
        self.draw_pads(world)
        self.draw_base(world)
        for plate in self.pressure_plates:
            plate.draw(world)
        for t in self.towers_group:
            disabled = t.pad_index in self.disabled_towers
            t.draw(world, selected=t.pad_index == self.selected_pad, tick=tick)
            if disabled:
                pygame.draw.circle(world, (255, 80, 80), (int(t.x), int(t.y)), 28, 2)
                jl = self.art.jammed_label
                world.blit(jl, (int(t.x) - jl.get_width() // 2, int(t.y) - 38))
        for zone in self.danger_zones:
            zone.draw(world)
        for beam in self.beams:
            self.draw_beam(world, *beam)
        for chain in self.lightning:
            self.draw_lightning(world, *chain)
        for p in self.projectiles_group:
            p.draw(world)
        for e in self.enemies_group:
            e.draw(world, self.font_sm)
        for s in self.shockwaves:
            s.draw(world)
        for h in self.hit_rings:
            h.draw(world)
        for p in self.particles_group:
            p.draw(world)
        for m in self.muzzle_flashes:
            m.draw(world)
        for t in self.texts:
            t.draw(world, self.font_sm)
        for d in self.dmg_numbers:
            d.draw(world, self.font_sm, self.font_md)
        for b in self.blockers:
            b.draw(world)
        self.player.draw(world, tick)
        if self.orbital_target:
            tx, ty = self.orbital_target
            pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.02)
            r = int(25 + (1 - self.orbital_timer) * 95 * pulse)
            pygame.draw.circle(world, (255, 180, 60), (tx, ty), r, 2)
            pygame.draw.circle(world, (255, 220, 120), (tx, ty), max(8, r // 4), 1)
        self.draw_crosshair(world)
        world.blit(self.art.vignette, (0, 0))
        world.blit(self.art.scanlines, (0, 0))
        self.screen.fill(COLORS["bg"])
        boss_alive = any(e.kind == "boss" for e in self.enemies_group)
        self.neon_fx.render_world(
            self.screen,
            world,
            (ox, oy),
            self.clock,
            self.settings,
            self.base_hp,
            self.max_base_hp,
            boss_alive,
        )
        self.draw_ui()
        self.draw_hover_tooltips()
        for banner in self.wave_banners:
            banner.draw(self.screen, self.font_lg, self.font_md)
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "settings":
            self.draw_settings()
        elif self.state == "cards":
            self.draw_cards()
        elif self.state == "crosspath" and self.crosspath_tower is not None:
            draw_crosspath_panel(
                self.screen,
                self.crosspath_tower.kind,
                self.crosspath_tower.level,
                pygame.mouse.get_pos(),
                self.font_lg,
                self.font_md,
                self.font_sm,
            )
        elif self.state == "paused":
            self.draw_center_panel("PAUSED", "Press P / ESC to resume")
        elif self.state == "game_over":
            self.draw_game_over()
        elif self.state == "victory":
            self.draw_victory()
        elif self.state == "hangar":
            self.draw_hangar()
        elif self.state == "achievements":
            self.draw_achievements()
        self._draw_achievement_toasts()
        pygame.display.flip()

    def draw_pads(self, surf: pygame.Surface) -> None:
    # تأكد من أن occupied هي مجموعة
        if not hasattr(self, 'occupied') or not isinstance(self.occupied, set):
            self.occupied = set()
    
        hover = self.find_pad(pygame.mouse.get_pos())
        selected_data = TOWERS[self.selected_tower]
        for i, (x, y) in enumerate(self.pads):
            occupied = i in self.occupied
            selected = i == self.selected_pad
            highlight = (i == hover or selected) and not occupied
            pad_img = self.art.pad_surface(occupied, highlight)
            surf.blit(pad_img, (x - pad_img.get_width() // 2, y - pad_img.get_height() // 2 + 2))
            if selected or i == hover:
                col = selected_data["accent"]
                if not occupied:
                    blit_glow(surf, x, y, int(selected_data["range"]), col, 18)
                    pygame.draw.circle(surf, mix(col, (255, 255, 255), 0.2), (x, y), int(selected_data["range"]), 1)

    def draw_base(self, surf: pygame.Surface) -> None:
        x, y = PATH_POINTS[-1]
        danger = 1 - clamp(self.base_hp / max(1, self.max_base_hp), 0, 1)
        col = mix((102, 185, 255), (255, 90, 120), danger)
        blit_glow(surf, x, y, 48, col, int(40 + danger * 30))
        pygame.draw.circle(surf, mix((8, 13, 22), col, 0.25), (x + 4, y + 6), 46)
        pygame.draw.rect(surf, (18, 32, 50), (x - 34, y - 34, 68, 68), border_radius=12)
        pygame.draw.rect(surf, mix((25, 45, 68), col, 0.35), (x - 34, y - 34, 68, 68), border_radius=12)
        pygame.draw.rect(surf, col, (x - 34, y - 34, 68, 68), 3, border_radius=12)
        pygame.draw.polygon(surf, mix((25, 45, 68), col, 0.6), [(x, y - 24), (x + 24, y), (x, y + 24), (x - 24, y)])
        pygame.draw.polygon(surf, (220, 240, 255), [(x, y - 12), (x + 10, y), (x, y + 12), (x - 10, y)])
        img = self.font_sm.render(f"BASE {self.base_hp}", True, COLORS["text"])
        sh = self.font_sm.render(f"BASE {self.base_hp}", True, (8, 12, 20))
        surf.blit(sh, (x - img.get_width() // 2 + 1, y + 46))
        surf.blit(img, (x - img.get_width() // 2, y + 45))

    def draw_beam(self, surf: pygame.Surface, a, b, color, life: float) -> None:
        draw_beam_glow(surf, a, b, color, life)

    def draw_lightning(self, surf: pygame.Surface, points: list[tuple[float, float]], color: tuple[int, int, int], life: float) -> None:
        if len(points) < 2:
            return
        for a, b in zip(points, points[1:]):
            mx = (a[0] + b[0]) / 2 + random.uniform(-8, 8)
            my = (a[1] + b[1]) / 2 + random.uniform(-8, 8)
            pygame.draw.lines(surf, mix((8, 13, 22), color, 0.55), False, [a, (mx, my), b], 7)
            pygame.draw.lines(surf, color, False, [a, (mx, my), b], 2)

    def draw_crosshair(self, surf: pygame.Surface) -> None:
        mx, my = pygame.mouse.get_pos()
        if mx >= FIELD_W:
            return
        col = WEAPONS[self.player.weapon]["color"]
        pygame.draw.circle(surf, mix((8, 14, 24), col, 0.3), (mx, my), 14)
        pygame.draw.circle(surf, col, (mx, my), 12, 2)
        pygame.draw.circle(surf, mix(col, (255, 255, 255), 0.5), (mx, my), 2)
        for dx, dy in ((-17, 0), (17, 0), (0, -17), (0, 17)):
            pygame.draw.line(surf, col, (mx + dx // 3, my + dy // 3), (mx + dx, my + dy), 2)

    def draw_hover_tooltips(self) -> None:
        mouse = pygame.mouse.get_pos()
        if mouse[0] >= FIELD_W:
            return
        for tower in self.towers_group:
            if dist(mouse, (tower.x, tower.y)) <= 24:
                draw_tower_tooltip(
                    self.screen,
                    tower.kind,
                    tower.level,
                    tower.path_a,
                    tower.path_b,
                    tower.spec_name,
                    mouse,
                    self.font_sm,
                )
                return
        for enemy in reversed(self.enemies_group.sprites()):
            if enemy.properties or enemy.elite or enemy.kind == "boss":
                if dist(mouse, (enemy.x, enemy.y)) <= enemy.radius + 10:
                    draw_enemy_tooltip(
                        self.screen,
                        enemy.kind,
                        enemy.hp,
                        enemy.max_hp,
                        enemy.properties,
                        mouse,
                        self.font_sm,
                    )
                    return

    def draw_ui(self) -> None:
        x = FIELD_W
        self.screen.blit(self.ui_panel, (x, 0))
        # header
        pygame.draw.rect(self.screen, mix(COLORS["panel2"], COLORS["blue"], 0.08), (x + 16, 12, UI_W - 32, 58), border_radius=8)
        self.text("SENTINEL ROUTE", x + 28, 20, self.font_lg, COLORS["text"])
        self.text("REBORN", x + 30, 52, self.font_sm, COLORS["green"])
        if self.settings.get("show_fps", True):
            fps_col = COLORS["green"] if self.fps_smooth >= 50 else COLORS["gold"] if self.fps_smooth >= 35 else COLORS["red"]
            self.text(f"{self.fps_smooth:02.0f} FPS", x + UI_W - 92, 52, self.font_sm, fps_col)
            self.text(f"{self.frame_ms_smooth:04.1f}ms", x + UI_W - 94, 34, self.font_sm, COLORS["muted"])

        # stat blocks
        self._hud_stat_block(x + 16, 82, "WAVE", str(self.wave), COLORS["blue"])
        self._hud_stat_block(x + 168, 82, "SCORE", str(self.score), COLORS["purple"])
        self._hud_bar_block(x + 16, 128, "BASE", self.base_hp, self.max_base_hp, COLORS["red"] if self.base_hp <= 6 else COLORS["blue"])
        self._hud_stat_block(x + 168, 128, "GOLD", f"${self.gold}", COLORS["gold"])
        self._hud_stat_block(x + 16, 174, "KILLS", str(self.kills), COLORS["green"])
        self._hud_stat_block(x + 168, 174, "BEST", f"W{self.best_wave}", COLORS["muted"])

        weapon = WEAPONS[self.player.weapon]
        pierce = int(self.perks.get("player_pierce", 0)) + int(weapon.get("pierce", 0))
        if self.player.weapon == "railgun":
            pierce += int(self.perks.get("railgun_pierce", 0))
        orb = f"Orbital {'READY' if self.orbital_cd <= 0 else f'{self.orbital_cd:.0f}s'}"
        self.card(x + 16, 218, UI_W - 32, 72, weapon["color"], [
            f"> {weapon['name']}" + (f"  +{pierce} pierce" if pierce else ""),
            "Z/X/C/B switch | Shift dash | V orbital | F Barricade",
            orb + (f" | Dash {self.player.dash_cd:.1f}s" if getattr(self.player, "dash_cd", 0) > 0 else " | Dash READY"),
        ])
        selected_tower_obj = next((t for t in self.towers_group if t.pad_index == self.selected_pad), None)
        tower_kind = selected_tower_obj.kind if selected_tower_obj is not None else self.selected_tower
        tower = TOWERS[tower_kind]
        discount = 1.0 - min(0.5, self.perks.get("build_discount", 0))
        cost = int(tower["cost"] * discount)
        icon = self.art.tower_icon(tower_kind)
        self.screen.blit(icon, (x + 24, 302))
        tower_action = "Click pad to place"
        tower_title = f"[{tower['slot']}] {tower['name']}  ${cost}"
        self.ui_target_rect = None
        self.ui_upgrade_rect = None
        self.ui_sell_rect = None
        if selected_tower_obj is not None:
            tower_action = "Click buttons below to manage."
            tower_title = f"{tower['name']} installed (Lv {selected_tower_obj.level})"
        self.card(x + 16, 296, UI_W - 32, 76, tower["accent"], [
            tower_title,
            tower["role"],
            tower_action,
        ])

        yy = 380
        if selected_tower_obj is not None:
            btn_w = (UI_W - 40) // 3
            self.ui_target_rect = pygame.Rect(x + 16, yy, btn_w, 28)
            self.ui_upgrade_rect = pygame.Rect(x + 16 + btn_w + 4, yy, btn_w, 28)
            self.ui_sell_rect = pygame.Rect(x + 16 + 2 * (btn_w + 4), yy, btn_w, 28)

            for r, label, col in [(self.ui_target_rect, "TARGET", COLORS["blue"]),
                                  (self.ui_upgrade_rect, "UPGRADE", COLORS["gold"]),
                                  (self.ui_sell_rect, "SELL", COLORS["red"])]:
                pygame.draw.rect(self.screen, mix(COLORS["panel2"], col, 0.15), r, border_radius=4)
                pygame.draw.rect(self.screen, col, r, 1, border_radius=4)
                self.text(label, r.x + r.w//2 - self.font_sm.size(label)[0]//2, r.y + 6, self.font_sm, col)
            yy += 40
        else:
            yy = 386

        syns = active_synergies(self.towers_group)
        if syns:
            pygame.draw.line(self.screen, (35, 58, 82), (x + 20, yy), (x + UI_W - 20, yy), 1)
            self.text("SYNERGIES", x + 24, yy + 8, self.font_sm, COLORS["gold"])
            for i, key in enumerate(syns[:3]):
                self.text("* " + SYNERGY_LABELS.get(key, key)[:30], x + 24, yy + 28 + i * 16, self.font_sm, COLORS["green"])
            yy += 44 + min(3, len(syns)) * 16
        self.text("TOWERS", x + 24, yy, self.font_md, COLORS["text"])
        yy += 28
        for kind, data in TOWERS.items():
            active = kind == self.selected_tower
            rect = pygame.Rect(x + 16, yy, UI_W - 32, 30)
            bg = mix(COLORS["panel2"], data["color"], 0.28 if active else 0.06)
            pygame.draw.rect(self.screen, bg, rect, border_radius=6)
            border = data["accent"] if active else (40, 65, 90)
            pygame.draw.rect(self.screen, border, rect, 2 if active else 1, border_radius=6)
            swatch = pygame.Rect(rect.x + 8, rect.y + 7, 16, 16)
            pygame.draw.rect(self.screen, data["color"], swatch, border_radius=3)
            pygame.draw.rect(self.screen, data["accent"], swatch, 1, border_radius=3)
            self.text(f"{data['slot']}  {data['name']}", x + 32, yy + 6, self.font_sm, COLORS["text"])
            self.text(f"${data['cost']}", x + UI_W - 58, yy + 6, self.font_sm, COLORS["gold"])
            yy += 33
        if self.owned_card_keys and yy < HEIGHT - 112:
            pygame.draw.line(self.screen, (35, 58, 82), (x + 20, yy + 4), (x + UI_W - 20, yy + 4), 1)
            self.text("CARDS", x + 24, yy + 12, self.font_sm, COLORS["purple"])
            for i, key in enumerate(self.owned_card_keys[-3:]):
                self.text("- " + key.replace("_", " ").title()[:18], x + 28, yy + 32 + i * 16, self.font_sm, COLORS["muted"])
            yy += 32 + min(3, len(self.owned_card_keys)) * 16
        # notice bar
        notice_y = HEIGHT - 36
        pygame.draw.rect(self.screen, (8, 14, 22), (x + 12, notice_y, UI_W - 24, 26), border_radius=6)
        pygame.draw.rect(self.screen, COLORS["gold"], (x + 12, notice_y, UI_W - 24, 26), 1, border_radius=6)
        self.text(self.notice[:42], x + 22, notice_y + 5, self.font_sm, COLORS["gold"])

    def _hud_stat_block(self, px: int, py: int, label: str, value: str, accent: tuple[int, int, int]) -> None:
        w, h = 136, 38
        pygame.draw.rect(self.screen, mix(COLORS["panel2"], accent, 0.06), (px, py, w, h), border_radius=6)
        pygame.draw.rect(self.screen, mix(accent, (255, 255, 255), 0.1), (px, py, w, 3), border_radius=6)
        self.text(label, px + 10, py + 4, self.font_sm, COLORS["muted"])
        self.text(value, px + 10, py + 18, self.font_hud, accent)

    def _hud_bar_block(self, px: int, py: int, label: str, value: int, max_val: int, accent: tuple[int, int, int]) -> None:
        w, h = 136, 38
        pygame.draw.rect(self.screen, mix(COLORS["panel2"], accent, 0.06), (px, py, w, h), border_radius=6)
        self.text(label, px + 10, py + 4, self.font_sm, COLORS["muted"])
        self.text(str(value), px + 10, py + 18, self.font_hud, accent)
        bar_w = w - 20
        pygame.draw.rect(self.screen, (12, 20, 30), (px + 10, py + 30, bar_w, 4), border_radius=2)
        ratio = clamp(value / max_val, 0, 1)
        if ratio > 0:
            pygame.draw.rect(self.screen, accent, (px + 10, py + 30, int(bar_w * ratio), 4), border_radius=2)

    def card(self, x: int, y: int, w: int, h: int, accent: tuple[int, int, int], lines: list[str]) -> None:
        pygame.draw.rect(self.screen, (5, 9, 15), (x + 4, y + 5, w, h), border_radius=10)
        pygame.draw.rect(self.screen, mix(COLORS["panel2"], accent, 0.08), (x, y, w, h), border_radius=10)
        pygame.draw.rect(self.screen, accent, (x, y, w, h), 2, border_radius=10)
        pygame.draw.rect(self.screen, accent, (x, y, w, 4), border_radius=10)
        for i, line in enumerate(lines):
            self.text(line, x + 14, y + 15 + i * 23, self.font_sm, COLORS["text"] if i == 0 else COLORS["muted"])

    def text(self, s: str, x: int, y: int, font: pygame.font.Font, color: tuple[int, int, int]) -> None:
        img = font.render(s, True, color)
        self.screen.blit(img, (x, y))

    def draw_menu(self) -> None:
        overlay = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 200))
        self.screen.blit(overlay, (0, 0))
        for s in self.menu_stars:
            pygame.draw.circle(self.screen, (80, 140, 200), (int(s["x"]), int(s["y"])), s["size"])
        pulse = 0.92 + 0.08 * math.sin(pygame.time.get_ticks() * 0.003)
        title = self.font_xl.render("SENTINEL ROUTE REBORN", True, mix(COLORS["text"], COLORS["blue"], 0.15 * pulse))
        self.screen.blit(title, (FIELD_W / 2 - title.get_width() / 2, 150))
        sub = self.font_md.render("Tower Defense + Operator Combat + Roguelite Cards", True, COLORS["green"])
        self.screen.blit(sub, (FIELD_W / 2 - sub.get_width() / 2, 218))
        self.draw_center_button("PRESS ENTER / CLICK TO START", 280, COLORS["blue"])
        diff = DIFFICULTIES[self.difficulty]
        mode = MODE_NAMES.get(self.game_mode, "Normal")
        self.draw_center_button(f"<  {diff['label'].upper()}  >   MODE: {mode.upper()} [M]", 355, MODE_COLORS.get(self.game_mode, COLORS["orange"]))
        self.draw_center_button("H - HANGAR (META UPGRADES)", 430, COLORS["gold"])
        self.draw_center_button("A - ACHIEVEMENTS", 505, COLORS["purple"])
        self.draw_center_button("S - SETTINGS", 580, COLORS["green"])
        self.text("P - Supporter Pack (opens web page)", FIELD_W / 2 - 140, 620, self.font_sm, COLORS["gold"])
        cores = self.meta.get("cores", 0)
        stats = f"Cores {cores}  |  Best W{self.best_wave}  |  Score {self.best_score}  |  Kills {self.total_kills}"
        self.text(stats, FIELD_W / 2 - self.font_sm.size(stats)[0] / 2, 660, self.font_sm, COLORS["muted"])
        self.text("Clear wave 20 to secure the route and win the run.", FIELD_W / 2 - 200, 690, self.font_sm, COLORS["muted"])

    def draw_settings(self) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 230))
        self.screen.blit(overlay, (0, 0))
        title = self.font_lg.render("SETTINGS", True, COLORS["text"])
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 180))
        shake = "ON" if self.settings.get("screen_shake", True) else "OFF"
        parts = "ON" if self.settings.get("particles", True) else "OFF"
        sound = "ON" if self.settings.get("sound", True) else "OFF"
        perf = "ON" if self.settings.get("performance_mode", False) else "OFF"
        fps = "ON" if self.settings.get("show_fps", True) else "OFF"
        quality = str(self.settings.get("graphics_quality", "psycho")).upper()
        bloom = "ON" if self.settings.get("bloom", True) else "OFF"
        fog = "ON" if self.settings.get("fog", True) else "OFF"
        chroma = "ON" if self.settings.get("chromatic", True) else "OFF"
        self.draw_center_button(f"1 - Screen Shake: {shake}", 135, COLORS["blue"])
        self.draw_center_button(f"2 - Particles: {parts}", 200, COLORS["green"])
        self.draw_center_button(f"3 - Sound: {sound}", 265, COLORS["purple"])
        self.draw_center_button(f"4 - Performance Mode: {perf}", 330, COLORS["gold"])
        self.draw_center_button(f"5 - FPS Counter: {fps}", 395, COLORS["orange"])
        self.draw_center_button(f"6 - Graphics Quality: {quality}", 460, COLORS["blue"])
        self.draw_center_button(f"7 - Bloom: {bloom}   8 - Fog: {fog}   9 - Chromatic: {chroma}", 525, COLORS["green"])
        hint = self.font_md.render("ESC - Back to menu", True, COLORS["muted"])
        self.screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, 602))

    def draw_center_button(self, label: str, y: int, accent: tuple[int, int, int]) -> None:
        rect = self.center_button_rect(y)
        pygame.draw.rect(self.screen, (4, 8, 14), (rect.x + 5, rect.y + 6, rect.w, rect.h), border_radius=12)
        pygame.draw.rect(self.screen, mix((14, 30, 45), accent, 0.18), rect, border_radius=12)
        pygame.draw.rect(self.screen, accent, rect, 3, border_radius=12)
        img = self.font_md.render(label, True, COLORS["text"])
        self.screen.blit(img, (rect.centerx - img.get_width() / 2, rect.centery - img.get_height() / 2))

    def card_rects(self) -> list[pygame.Rect]:
        w, h, gap = 280, 240, 24
        total = w * 3 + gap * 2
        start = FIELD_W // 2 - total // 2
        y = 220
        return [pygame.Rect(start + i * (w + gap), y, w, h) for i in range(3)]

    def draw_cards(self) -> None:
        overlay = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 235))
        self.screen.blit(overlay, (0, 0))
        title = self.font_lg.render("CHOOSE YOUR UPGRADE", True, COLORS["text"])
        sub = self.font_md.render("Pick one card - effects stack for the run", True, COLORS["muted"])
        self.screen.blit(title, (FIELD_W / 2 - title.get_width() / 2, 130))
        self.screen.blit(sub, (FIELD_W / 2 - sub.get_width() / 2, 172))
        if self.last_wave_summary:
            summary = self.font_sm.render(self.last_wave_summary[:72], True, COLORS["gold"])
            self.screen.blit(summary, (FIELD_W / 2 - summary.get_width() / 2, 202))
        mx, my = pygame.mouse.get_pos()
        for i, rect in enumerate(self.card_rects()):
            if i >= len(self.cards):
                continue
            card = self.cards[i]
            hover = rect.collidepoint(mx, my)
            lift = 8 if hover else 0
            draw_rect = rect.move(0, -lift)
            glow = self.art.card_glow(card.rarity)
            if hover:
                self.screen.blit(glow, draw_rect.move(-5, -5))
            shadow = draw_rect.move(6, 10 - lift // 2)
            pygame.draw.rect(self.screen, (2, 5, 10), shadow, border_radius=16)
            fill = mix((10, 18, 30), card.color, 0.14 if hover else 0.07)
            pygame.draw.rect(self.screen, fill, draw_rect, border_radius=16)

            self.screen.set_clip(draw_rect)
            hex_size = 16
            for hx in range(draw_rect.x - 20, draw_rect.right + 20, int(hex_size * 1.732)):
                for hy in range(draw_rect.y - 20, draw_rect.bottom + 20, int(hex_size * 1.5)):
                    offset_x = int(hex_size * 1.732 / 2) if (hy // int(hex_size * 1.5)) % 2 != 0 else 0
                    cx, cy = hx + offset_x, hy
                    pts = [
                        (cx, cy - hex_size), (cx + int(hex_size * 0.866), cy - hex_size // 2),
                        (cx + int(hex_size * 0.866), cy + hex_size // 2), (cx, cy + hex_size),
                        (cx - int(hex_size * 0.866), cy + hex_size // 2), (cx - int(hex_size * 0.866), cy - hex_size // 2)
                    ]
                    pygame.draw.polygon(self.screen, mix(fill, card.color, 0.1), pts, 1)
            scan_y = (pygame.time.get_ticks() / 15.0) % draw_rect.h
            scan_rect = pygame.Rect(draw_rect.x, draw_rect.y + scan_y, draw_rect.w, 4)
            pygame.draw.rect(self.screen, mix(card.color, (255, 255, 255), 0.2), scan_rect, border_radius=2)
            self.screen.set_clip(None)

            pygame.draw.rect(self.screen, card.color, draw_rect, 4 if hover else 2, border_radius=16)
            pygame.draw.rect(self.screen, card.color, (draw_rect.x, draw_rect.y, draw_rect.w, 10), border_radius=16)
            badge = pygame.Rect(draw_rect.x + 14, draw_rect.y + 18, 36, 36)
            pygame.draw.circle(self.screen, mix((5, 10, 18), card.color, 0.3), badge.center, 18)
            pygame.draw.circle(self.screen, card.color, badge.center, 18, 2)
            self.text(str(i + 1), draw_rect.x + 22, draw_rect.y + 26, self.font_lg, card.color)
            icon_rect = pygame.Rect(draw_rect.x + 60, draw_rect.y + 22, 48, 48)
            pygame.draw.rect(self.screen, mix((8, 14, 24), card.color, 0.2), icon_rect, border_radius=10)
            pygame.draw.rect(self.screen, card.color, icon_rect, 2, border_radius=10)
            rarity_img = self.art.font_card_rarity.render(card.rarity, True, card.color)
            self.screen.blit(rarity_img, (draw_rect.x + 118, draw_rect.y + 30))
            title_img = self.font_md.render(card.title, True, COLORS["text"])
            self.screen.blit(title_img, (draw_rect.x + 18, draw_rect.y + 82))
            pygame.draw.line(self.screen, mix(card.color, (60, 80, 100), 0.5),
                             (draw_rect.x + 16, draw_rect.y + 112), (draw_rect.right - 16, draw_rect.y + 112), 1)
            wrapped = self.wrap(card.body, 30)
            for j, line in enumerate(wrapped[:5]):
                col = COLORS["muted"] if j > 0 else mix(COLORS["text"], card.color, 0.15)
                self.text(line, draw_rect.x + 18, draw_rect.y + 124 + j * 22, self.font_sm, col)
            hint = self.font_sm.render("CLICK OR PRESS KEY", True, mix(card.color, COLORS["muted"], 0.4))
            self.screen.blit(hint, (draw_rect.centerx - hint.get_width() // 2, draw_rect.bottom - 28))

    def wrap(self, text: str, width: int) -> list[str]:
        words = text.split()
        lines: list[str] = []
        cur = ""
        for word in words:
            if len(cur) + len(word) + 1 > width:
                lines.append(cur)
                cur = word
            else:
                cur = word if not cur else cur + " " + word
        if cur:
            lines.append(cur)
        return lines

    def draw_center_panel(self, title: str, subtitle: str) -> None:
        overlay = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 175))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(FIELD_W // 2 - 250, 270, 500, 145)
        pygame.draw.rect(self.screen, (6, 12, 20), panel, border_radius=14)
        pygame.draw.rect(self.screen, COLORS["blue"], panel, 3, border_radius=14)
        img = self.font_lg.render(title, True, COLORS["text"])
        self.screen.blit(img, (panel.centerx - img.get_width() / 2, panel.y + 35))
        img2 = self.font_md.render(subtitle, True, COLORS["muted"])
        self.screen.blit(img2, (panel.centerx - img2.get_width() / 2, panel.y + 88))

    def draw_game_over(self) -> None:
        overlay = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 200))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(FIELD_W // 2 - 280, 200, 560, 320)
        pygame.draw.rect(self.screen, (6, 12, 20), panel, border_radius=16)
        pygame.draw.rect(self.screen, COLORS["red"], panel, 3, border_radius=16)
        title = self.font_lg.render("MISSION FAILED", True, COLORS["text"])
        self.screen.blit(title, (panel.centerx - title.get_width() // 2, panel.y + 28))
        lines = [
            f"Wave Reached: {self.wave}",
            f"Score: {self.score}",
            f"Kills This Run: {self.kills}",
            f"Towers Built: {len(self.towers_group)}",
            f"Cards Taken: {len(self.owned_card_keys)}",
            f"Best Wave: {self.best_wave}  |  Best Score: {self.best_score}",
            f"Lifetime Kills: {self.total_kills}  |  Total Runs: {self.total_runs}",
        ]
        for i, line in enumerate(lines):
            col = COLORS["gold"] if i == 0 else COLORS["muted"] if i >= 5 else COLORS["text"]
            img = self.font_md.render(line, True, col)
            self.screen.blit(img, (panel.centerx - img.get_width() // 2, panel.y + 80 + i * 30))
        hint = self.font_md.render("R - Restart   |   ESC - Main Menu", True, COLORS["green"])
        self.screen.blit(hint, (panel.centerx - hint.get_width() // 2, panel.bottom - 42))
        cores = self.font_md.render(f"+{self.run_cores_earned} Cores earned", True, COLORS["gold"])
        self.screen.blit(cores, (panel.centerx - cores.get_width() // 2, panel.bottom - 72))

    def draw_victory(self) -> None:
        overlay = pygame.Surface((FIELD_W, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 12, 8, 210))
        self.screen.blit(overlay, (0, 0))
        panel = pygame.Rect(FIELD_W // 2 - 300, 170, 600, 380)
        pygame.draw.rect(self.screen, (6, 20, 14), panel, border_radius=16)
        pygame.draw.rect(self.screen, COLORS["green"], panel, 3, border_radius=16)
        title = self.font_xl.render("ROUTE SECURED", True, COLORS["green"])
        self.screen.blit(title, (panel.centerx - title.get_width() // 2, panel.y + 24))
        lines = [
            f"Victory on {DIFFICULTIES[self.difficulty]['label']}!",
            f"Final Score: {self.score}",
            f"Kills: {self.kills}  |  Towers: {len(self.towers_group)}",
            f"Cards: {len(self.owned_card_keys)}  |  Bosses: {self.boss_kills_run}",
            f"+{self.run_cores_earned} Cores  (Total: {self.meta.get('cores', 0)})",
        ]
        for i, line in enumerate(lines):
            img = self.font_md.render(line, True, COLORS["text"] if i else COLORS["gold"])
            self.screen.blit(img, (panel.centerx - img.get_width() // 2, panel.y + 100 + i * 34))
        hint = self.font_md.render("R - New Run   |   ESC - Main Menu", True, COLORS["muted"])
        self.screen.blit(hint, (panel.centerx - hint.get_width() // 2, panel.bottom - 40))

    def draw_hangar(self) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 235))
        self.screen.blit(overlay, (0, 0))
        title = self.font_lg.render("HANGAR - PERMANENT UPGRADES", True, COLORS["gold"])
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 50))
        cores = self.font_md.render(f"Cores: {self.meta.get('cores', 0)}", True, COLORS["green"])
        self.screen.blit(cores, (WIDTH // 2 - cores.get_width() // 2, 95))
        y = 140
        for i, up in enumerate(META_UPGRADES):
            lvl = self.meta["upgrade_levels"].get(up.id, 0)
            cost = upgrade_cost(up, lvl) if lvl < up.max_level else 0
            rect = pygame.Rect(WIDTH // 2 - 340, y, 680, 62)
            pygame.draw.rect(self.screen, mix(COLORS["panel2"], COLORS["blue"], 0.08), rect, border_radius=8)
            pygame.draw.rect(self.screen, (45, 75, 104), rect, 1, border_radius=8)
            key = f"{i + 1}" if i < 6 else "."
            self.text(f"[{key}] {up.name}  Lv {lvl}/{up.max_level}", rect.x + 14, rect.y + 10, self.font_md, COLORS["text"])
            self.text(up.desc, rect.x + 14, rect.y + 34, self.font_sm, COLORS["muted"])
            if lvl < up.max_level:
                self.text(f"{cost} cores", rect.right - 90, rect.y + 20, self.font_md, COLORS["gold"])
            else:
                self.text("MAX", rect.right - 70, rect.y + 20, self.font_md, COLORS["green"])
            y += 72
        hint = self.font_md.render("Press 1-6 to buy  |  ESC - Back", True, COLORS["muted"])
        self.screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 50))

    def draw_achievements(self) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 7, 12, 235))
        self.screen.blit(overlay, (0, 0))
        title = self.font_lg.render("ACHIEVEMENTS", True, COLORS["purple"])
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 40))
        unlocked = set(self.meta.get("achievements", []))
        y = 100
        cols = 2
        for i, ach in enumerate(ACHIEVEMENTS):
            col = i % cols
            row = i // cols
            px = 80 + col * (WIDTH // 2 - 60)
            py = 100 + row * 58
            done = ach.id in unlocked
            rect = pygame.Rect(px, py, WIDTH // 2 - 100, 50)
            bg = mix(COLORS["panel2"], COLORS["green"], 0.12 if done else 0)
            pygame.draw.rect(self.screen, bg, rect, border_radius=6)
            pygame.draw.rect(self.screen, COLORS["green"] if done else (50, 70, 90), rect, 1, border_radius=6)
            self.text(ach.title + (" OK" if done else ""), rect.x + 10, rect.y + 8, self.font_sm, COLORS["text"] if done else COLORS["muted"])
            self.text(f"{ach.desc}  (+{ach.reward})", rect.x + 10, rect.y + 26, self.font_sm, COLORS["muted"])
        hint = self.font_md.render(f"{len(unlocked)}/{len(ACHIEVEMENTS)} unlocked  |  ESC - Back", True, COLORS["muted"])
        self.screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, HEIGHT - 40))

    def _draw_achievement_toasts(self) -> None:
        for i, (msg, _) in enumerate(self.achievement_toast[-3:]):
            y = HEIGHT - 80 - i * 36
            w = self.font_sm.size(msg)[0] + 24
            x = FIELD_W // 2 - w // 2
            pygame.draw.rect(self.screen, (12, 24, 18), (x, y, w, 28), border_radius=6)
            pygame.draw.rect(self.screen, COLORS["green"], (x, y, w, 28), 1, border_radius=6)
            self.text(msg, x + 12, y + 6, self.font_sm, COLORS["green"])