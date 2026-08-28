from __future__ import annotations

import json
import math
import random
import time
import tkinter as tk
from dataclasses import dataclass, field
from pathlib import Path

WINDOW_WIDTH = 1360
WINDOW_HEIGHT = 760
PANEL_WIDTH = 360
PLAYFIELD_WIDTH = WINDOW_WIDTH - PANEL_WIDTH
FPS_MS = 16
PATH_WIDTH = 54
BUILD_CELL_SIZE = 24
BUILD_CELL_HALF = BUILD_CELL_SIZE / 2
BUILD_CELL_SNAP = BUILD_CELL_SIZE * 0.78
BASE_STARTING_HP = 18
BASE_MAX_HP = 24
SHIELD_PULSE_COOLDOWN = 24.0
SHIELD_PULSE_REPAIR = 3
SHIELD_PULSE_RADIUS = 320
SHIELD_PULSE_SLOW_FACTOR = 0.36
SHIELD_PULSE_SLOW_DURATION = 2.75
SHIELD_PULSE_SHIELD_STRIP_RATIO = 0.16

PATH_POINTS = [
    (70, 110),
    (320, 110),
    (320, 230),
    (120, 230),
    (120, 420),
    (460, 420),
    (460, 290),
    (760, 290),
    (760, 560),
    (170, 560),
    (170, 660),
    (930, 660),
]

TOWER_TYPES = {
    "blaster": {
        "label": "Blaster Turret",
        "role": "Rapid close-range fire",
        "cost": 60,
        "range": 165,
        "cooldown": 0.55,
        "damage": 13,
        "bullet_speed": 430,
        "bullet_color": "#ffcf88",
        "tower_color": "#ff8f3d",
        "accent": "#ffd9a3",
    },
    "sniper": {
        "label": "Rail Tower",
        "role": "Long-range burst",
        "cost": 95,
        "range": 270,
        "cooldown": 1.25,
        "damage": 30,
        "bullet_speed": 650,
        "bullet_color": "#c8ecff",
        "tower_color": "#67b8ff",
        "accent": "#dff3ff",
    },
    "cryo": {
        "label": "Cryo Coil",
        "role": "Slow and control",
        "cost": 80,
        "range": 155,
        "cooldown": 0.9,
        "damage": 7,
        "bullet_speed": 390,
        "bullet_color": "#9ef6ef",
        "tower_color": "#2ec4b6",
        "accent": "#d1fff8",
        "slow_factor": 0.58,
        "slow_duration": 1.5,
    },
    "rocket": {
        "label": "Rocket Pad",
        "role": "Splash missile platform",
        "cost": 130,
        "range": 235,
        "cooldown": 1.75,
        "damage": 26,
        "bullet_speed": 285,
        "bullet_color": "#ff9b74",
        "tower_color": "#c4512f",
        "accent": "#ffd4b3",
        "splash_radius": 52,
        "trail_variant": "rocket",
    },
    "tesla": {
        "label": "Tesla Coil",
        "role": "Chain lightning",
        "cost": 110,
        "range": 180,
        "cooldown": 1.1,
        "damage": 18,
        "bullet_speed": 0,
        "bullet_color": "#ffffff",
        "tower_color": "#6a4c93",
        "accent": "#d7b4ff",
        "chain_count": 3,
    },
    "laser": {
        "label": "Laser Beam",
        "role": "Continuous melting",
        "cost": 150,
        "range": 210,
        "cooldown": 0.1,
        "damage": 4.5,
        "bullet_speed": 0,
        "bullet_color": "#ff3366",
        "tower_color": "#8c1c40",
        "accent": "#ff88aa",
        "continuous": True,
    },
}

PLAYER_WEAPONS = {
    "rifle": {
        "slot": "1",
        "label": "Pulse Rifle",
        "role": "Fast kinetic pressure",
        "cooldown": 0.16,
        "damage": 14,
        "speed": 700,
        "radius": 4,
        "color": "#fff0b5",
        "accent": "#ffd86e",
        "trail_variant": "rifle",
    },
    "venom": {
        "slot": "2",
        "label": "Venom Launcher",
        "role": "Toxic decay over time",
        "cooldown": 0.24,
        "damage": 6,
        "speed": 540,
        "radius": 7,
        "color": "#8dff6d",
        "accent": "#47f07f",
        "trail_variant": "venom",
        "poison_dps": 11,
        "poison_duration": 3.0,
    },
    "shotgun": {
        "slot": "3",
        "label": "Plasma Shotgun",
        "role": "Burst cone damage",
        "cooldown": 0.55,
        "damage": 12,
        "speed": 480,
        "radius": 4,
        "color": "#ff8be6",
        "accent": "#ffb8ef",
        "trail_variant": "rifle",
        "is_shotgun": True,
    },
}

SAVE_FILE = Path(__file__).with_name("sentinel_route_progress.json")
TARGET_MODES = ("first", "strong", "last")
TARGET_MODE_LABELS = {
    "first": "First",
    "strong": "Strong",
    "last": "Last",
}


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def normalize(dx: float, dy: float) -> tuple[float, float]:
    length = math.hypot(dx, dy)
    if length == 0:
        return 0.0, 0.0
    return dx / length, dy / length


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def blend_color(color_a: str, color_b: str, amount: float) -> str:
    amount = clamp(amount, 0.0, 1.0)
    a = hex_to_rgb(color_a)
    b = hex_to_rgb(color_b)
    mixed = tuple(int(a[i] + (b[i] - a[i]) * amount) for i in range(3))
    return rgb_to_hex(mixed)


def polygon_points(cx: float, cy: float, radius: float, sides: int, rotation: float = 0.0) -> list[float]:
    points: list[float] = []
    for index in range(sides):
        angle = rotation + math.tau * index / sides
        points.extend((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


def point_to_segment_distance(point: tuple[float, float], start: tuple[float, float],
                              end: tuple[float, float]) -> float:
    px, py = point
    ax, ay = start
    bx, by = end
    abx = bx - ax
    aby = by - ay
    segment_length_sq = abx * abx + aby * aby
    if segment_length_sq == 0:
        return distance(point, start)
    t = ((px - ax) * abx + (py - ay) * aby) / segment_length_sq
    t = clamp(t, 0.0, 1.0)
    closest_x = ax + abx * t
    closest_y = ay + aby * t
    return distance(point, (closest_x, closest_y))


def distance_to_path(point: tuple[float, float]) -> float:
    return min(
        point_to_segment_distance(point, PATH_POINTS[index], PATH_POINTS[index + 1])
        for index in range(len(PATH_POINTS) - 1)
    )


def generate_build_cells() -> list[tuple[float, float]]:
    cells: list[tuple[float, float]] = []
    inner_radius = PATH_WIDTH / 2 + 8
    outer_radius = PATH_WIDTH / 2 + 62
    x_start = int(BUILD_CELL_HALF + 10)
    x_end = int(PLAYFIELD_WIDTH - BUILD_CELL_HALF - 10)
    y_start = int(BUILD_CELL_HALF + 18)
    y_end = int(WINDOW_HEIGHT - BUILD_CELL_HALF - 94)

    for y in range(y_start, y_end, BUILD_CELL_SIZE):
        for x in range(x_start, x_end, BUILD_CELL_SIZE):
            cell = (float(x), float(y))
            path_distance = distance_to_path(cell)
            if not inner_radius < path_distance < outer_radius:
                continue
            if distance(cell, PATH_POINTS[0]) < 56 or distance(cell, PATH_POINTS[-1]) < 72:
                continue
            cells.append(cell)
    return cells


BUILD_CELLS = generate_build_cells()


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    size: float
    color: str

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.96
        self.vy *= 0.96
        self.life -= dt
        self.size = max(1.0, self.size - dt * 10.0)
        return self.life > 0


@dataclass
class TextParticle:
    x: float
    y: float
    text: str
    color: str
    life: float
    max_life: float
    vy: float

    def update(self, dt: float) -> bool:
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0


@dataclass
class LightningChain:
    points: list[tuple[float, float]]
    color: str
    life: float
    max_life: float

    def update(self, dt: float) -> bool:
        self.life -= dt
        return self.life > 0


@dataclass
class Projectile:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    radius: float
    color: str
    source: str
    life: float
    trail_variant: str = "normal"
    phase: float = 0.0
    splash_radius: float = 0.0
    slow_factor: float = 1.0
    slow_duration: float = 0.0
    poison_dps: float = 0.0
    poison_duration: float = 0.0
    burn_dps: float = 0.0
    burn_duration: float = 0.0
    pierce: int = 0
    ignore_armor: bool = False
    age: float = 0.0
    hit_targets: set[int] = field(default_factory=set)

    def update(self, dt: float) -> bool:
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        on_screen = -40 <= self.x <= PLAYFIELD_WIDTH + 40 and -40 <= self.y <= WINDOW_HEIGHT + 40
        return self.life > 0 and on_screen


@dataclass
class Shockwave:
    x: float
    y: float
    radius: float
    growth: float
    life: float
    color: str
    width: float = 3.0

    def update(self, dt: float) -> bool:
        self.radius += self.growth * dt
        self.life -= dt
        self.width = max(1.0, self.width - dt * 3.0)
        return self.life > 0


@dataclass
class Tower:
    x: float
    y: float
    kind: str
    cell_index: int
    level: int = 1
    cooldown_left: float = 0.0
    barrel_angle: float = 0.0
    target_mode: str = "first"
    beam_charge: float = 0.0

    def update(self, dt: float) -> None:
        self.cooldown_left = max(0.0, self.cooldown_left - dt)


@dataclass
class Enemy:
    x: float
    y: float
    hp: float
    max_hp: float
    speed: float
    reward: int
    radius: float
    color: str
    kind: str
    path_index: int = 1
    slow_factor: float = 1.0
    slow_timer: float = 0.0
    hit_flash: float = 0.0
    poison_dps: float = 0.0
    poison_timer: float = 0.0
    burn_dps: float = 0.0
    burn_timer: float = 0.0
    armor: float = 0.0
    shield: float = 0.0
    dodge_chance: float = 0.0
    spawn_on_death: int = 0
    spawn_kind: str = ""
    boss_last_spawn_hp: float = 0.0
    enemy_id: int = 0

    def progress_value(self) -> float:
        next_index = min(self.path_index, len(PATH_POINTS) - 1)
        next_point = PATH_POINTS[next_index]
        return self.path_index + (1000.0 - distance((self.x, self.y), next_point)) / 1000.0

    def apply_slow(self, factor: float, duration: float) -> None:
        self.slow_factor = min(self.slow_factor, factor)
        self.slow_timer = max(self.slow_timer, duration)

    def apply_poison(self, dps: float, duration: float) -> None:
        self.poison_dps = max(self.poison_dps, dps)
        self.poison_timer = max(self.poison_timer, duration)

    def apply_burn(self, dps: float, duration: float) -> None:
        self.burn_dps = max(self.burn_dps, dps)
        self.burn_timer = max(self.burn_timer, duration)

    def update(self, dt: float) -> bool:
        self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.slow_timer > 0:
            self.slow_timer = max(0.0, self.slow_timer - dt)
            if self.slow_timer == 0:
                self.slow_factor = 1.0
        if self.poison_timer > 0:
            self.poison_timer = max(0.0, self.poison_timer - dt)
            self.hp -= self.poison_dps * dt
            if self.poison_timer == 0:
                self.poison_dps = 0.0
        if self.burn_timer > 0:
            self.burn_timer = max(0.0, self.burn_timer - dt)
            self.hp -= self.burn_dps * dt
            if self.burn_timer == 0:
                self.burn_dps = 0.0

        if self.path_index >= len(PATH_POINTS):
            return True

        target_x, target_y = PATH_POINTS[self.path_index]
        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.hypot(dx, dy)
        if dist == 0:
            self.path_index += 1
            return self.path_index >= len(PATH_POINTS)

        step = self.speed * self.slow_factor * dt
        if dist <= step:
            self.x = target_x
            self.y = target_y
            self.path_index += 1
            return self.path_index >= len(PATH_POINTS)

        nx, ny = dx / dist, dy / dist
        self.x += nx * step
        self.y += ny * step
        return False


class TowerDefenseGame:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Sentinel Route TD")
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.resizable(False, False)
        self.root.attributes("-fullscreen", True)
        self.root.bind("<Escape>", lambda e: self.root.attributes("-fullscreen", False))
        self.root.bind("<F11>", lambda e: self.root.attributes("-fullscreen", not self.root.attributes("-fullscreen")))
        self.root.configure(bg="#0b1320")

        self.canvas = tk.Canvas(
            self.root,
            width=PLAYFIELD_WIDTH,
            height=WINDOW_HEIGHT,
            bg="#0d1826",
            highlightthickness=0,
            cursor="crosshair",
        )
        self.canvas.pack(side=tk.LEFT)

        self.panel = tk.Frame(self.root, width=PANEL_WIDTH, bg="#111d2f")
        self.panel.pack(side=tk.RIGHT, fill=tk.Y)
        self.panel.pack_propagate(False)

        self.stats_var = tk.StringVar()
        self.wave_var = tk.StringVar()
        self.mode_var = tk.StringVar()
        self.weapon_var = tk.StringVar()
        self.selection_var = tk.StringVar()
        self.notice_var = tk.StringVar()
        self.buttons: dict[str, tk.Button] = {}
        self.scene_time = 0.0
        self.best_score = 0
        self.best_wave = 0
        self.load_progress()

        backdrop_rng = random.Random(14)
        self.backdrop_nodes = [
            (
                backdrop_rng.randint(40, PLAYFIELD_WIDTH - 40),
                backdrop_rng.randint(40, WINDOW_HEIGHT - 130),
                backdrop_rng.randint(22, 60),
                backdrop_rng.choice(["#17314a", "#183851", "#21425d", "#1d3b56"]),
            )
            for _ in range(18)
        ]
        skyline_rng = random.Random(23)
        self.skyline_blocks = []
        x_cursor = -10
        while x_cursor < PLAYFIELD_WIDTH + 40:
            width = skyline_rng.randint(32, 82)
            height = skyline_rng.randint(90, 220)
            self.skyline_blocks.append((x_cursor, width, height))
            x_cursor += skyline_rng.randint(22, 54)

        self.last_frame_time = time.perf_counter()
        self.keys_held: set[str] = set()
        self.mouse_pos = (PATH_POINTS[0][0], PATH_POINTS[0][1])
        self.mouse_down = False
        self.selected_tower: str | None = None
        self.selected_cell_index: int | None = None

        self.player_x = 120.0
        self.player_y = 120.0
        self.player_radius = 15
        self.player_base_speed = 300.0
        self.player_cooldown = 0.0
        self.player_facing = 0.0
        self.current_weapon = "rifle"
        self.weapon_swap_timer = 0.0
        self.wave_banner_timer = 0.0
        self.wave_banner_text = ""
        self.paused = False
        self.wave_leaks = 0
        self.wave_bonus_paid = False
        self.player_upgrades = {
            "damage": 1,
            "cadence": 1,
            "mobility": 1,
            "toxin": 1,
        }

        self.gold = 170
        self.base_max_hp = BASE_MAX_HP
        self.base_hp = BASE_STARTING_HP
        self.score = 0
        self.wave = 0
        self.pending_spawns = 0
        self.wave_spawned = 0
        self.spawn_delay = 1.0
        self.wave_break = 1.5
        self.game_over = False

        self.enemies: list[Enemy] = []
        self.projectiles: list[Projectile] = []
        self.towers: list[Tower] = []
        self.particles: list[Particle] = []
        self.text_particles: list[TextParticle] = []
        self.shockwaves: list[Shockwave] = []
        self.lightning_chains: list[LightningChain] = []
        self.occupied_pads: set[int] = set()

        self.screen_shake_time = 0.0
        self.screen_shake_duration = 0.0
        self.screen_shake_amp = 0.0
        self.orbital_strike_cooldown = 0.0
        self.orbital_strike_active = False
        self.orbital_strike_pos = (0.0, 0.0)
        self.orbital_strike_timer = 0.0
        self.shield_pulse_cooldown = 0.0
        self.shield_pulse_flash = 0.0
        self.next_enemy_id = 1
        self.spawned_enemy_buffer: list[Enemy] | None = None

        self.build_ui()
        self.bind_inputs()
        self.start_next_wave(initial=True)
        self.update_ui()
        self.game_loop()

    def build_ui(self) -> None:
        title = tk.Label(
            self.panel,
            text="SENTINEL ROUTE // FORGE",
            bg="#111d2f",
            fg="#f7fbff",
            font=("Segoe UI", 20, "bold"),
            anchor="w",
            justify="left",
        )
        title.pack(fill=tk.X, padx=16, pady=(16, 2))

        tk.Label(
            self.panel,
            text="Dense build-grid | mergeable micro platforms",
            bg="#111d2f",
            fg="#93b6dd",
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        ).pack(fill=tk.X, padx=16, pady=(0, 8))

        tk.Frame(self.panel, bg="#3f6a93", height=3).pack(fill=tk.X, padx=16, pady=(0, 10))

        info_style = {
            "justify": "left",
            "anchor": "w",
            "padx": 12,
            "pady": 8,
            "highlightthickness": 1,
        }

        tk.Label(
            self.panel,
            textvariable=self.stats_var,
            bg="#16283e",
            fg="#f4f8ff",
            font=("Consolas", 11, "bold"),
            highlightbackground="#335478",
            **info_style,
        ).pack(fill=tk.X, padx=16)

        tk.Label(
            self.panel,
            textvariable=self.wave_var,
            bg="#1a3150",
            fg="#d8e6ff",
            font=("Segoe UI", 10, "bold"),
            highlightbackground="#456f9d",
            **info_style,
        ).pack(fill=tk.X, padx=16, pady=(8, 0))

        tk.Label(
            self.panel,
            textvariable=self.mode_var,
            bg="#16273d",
            fg="#ffd67c",
            font=("Segoe UI", 9, "bold"),
            highlightbackground="#745c2f",
            **info_style,
        ).pack(fill=tk.X, padx=16, pady=(8, 0))

        tk.Label(
            self.panel,
            textvariable=self.weapon_var,
            bg="#172c32",
            fg="#97ffb0",
            font=("Segoe UI", 9, "bold"),
            highlightbackground="#2c7e5b",
            **info_style,
        ).pack(fill=tk.X, padx=16, pady=(8, 0))

        tk.Label(
            self.panel,
            textvariable=self.selection_var,
            bg="#1a2434",
            fg="#cddcff",
            font=("Segoe UI", 9, "bold"),
            highlightbackground="#4a5f84",
            **info_style,
        ).pack(fill=tk.X, padx=16, pady=(8, 0))

        tk.Label(
            self.panel,
            text="ARSENAL",
            bg="#111d2f",
            fg="#e7f0ff",
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill=tk.X, padx=16, pady=(10, 4))

        self.add_tower_button("blaster")
        self.add_tower_button("sniper")
        self.add_tower_button("cryo")
        self.add_tower_button("rocket")
        self.add_tower_button("tesla")
        self.add_tower_button("laser")

        action_frame = tk.Frame(self.panel, bg="#111d2f")
        action_frame.pack(fill=tk.X, padx=16, pady=(8, 0))
        tk.Button(
            action_frame,
            text="Upgrade Selected (U)",
            command=self.upgrade_selected_tower,
            bg="#2f496d",
            fg="#eef4ff",
            activebackground="#426388",
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(fill=tk.X)
        tk.Button(
            action_frame,
            text="Merge Selected (M)",
            command=self.merge_selected_tower,
            bg="#5b3d6e",
            fg="#fff0ff",
            activebackground="#77508f",
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(fill=tk.X, pady=(6, 0))
        tk.Button(
            action_frame,
            text="Target Mode (T)",
            command=self.cycle_selected_tower_target_mode,
            bg="#2d6070",
            fg="#eef7ff",
            activebackground="#3f7f94",
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(fill=tk.X, pady=(6, 0))
        tk.Button(
            action_frame,
            text="Sell Selected (X)",
            command=self.sell_selected_tower,
            bg="#734436",
            fg="#fff3ef",
            activebackground="#935746",
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(fill=tk.X, pady=(6, 0))

        tk.Label(
            self.panel,
            text="OPERATOR LAB",
            bg="#111d2f",
            fg="#d6efff",
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill=tk.X, padx=16, pady=(10, 4))

        player_frame = tk.Frame(self.panel, bg="#111d2f")
        player_frame.pack(fill=tk.X, padx=16)
        player_buttons = [
            ("Damage (J)", lambda: self.upgrade_player("damage"), "#70492d"),
            ("Cadence (K)", lambda: self.upgrade_player("cadence"), "#2d5670"),
            ("Mobility (L)", lambda: self.upgrade_player("mobility"), "#2f7044"),
            ("Toxin (O)", lambda: self.upgrade_player("toxin"), "#46702f"),
        ]
        for index, (label, command, bg) in enumerate(player_buttons):
            button = tk.Button(
                player_frame,
                text=label,
                command=command,
                bg=bg,
                fg="#eef7ff",
                activebackground=blend_color(bg, "#ffffff", 0.18),
                relief=tk.FLAT,
                font=("Segoe UI", 8, "bold"),
                pady=6,
            )
            row = index // 2
            column = index % 2
            button.grid(row=row, column=column, sticky="ew", padx=(0, 6) if column == 0 else (6, 0), pady=(0, 6))
        player_frame.grid_columnconfigure(0, weight=1)
        player_frame.grid_columnconfigure(1, weight=1)
        tk.Button(
            self.panel,
            text="Operator Fusion (I)",
            command=self.fuse_operator,
            bg="#5a2f70",
            fg="#faf1ff",
            activebackground="#754091",
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            pady=6,
        ).pack(fill=tk.X, padx=16, pady=(2, 0))

        utility_frame = tk.Frame(self.panel, bg="#111d2f")
        utility_frame.pack(fill=tk.X, padx=16, pady=(6, 0))
        utility_buttons = [
            ("Cancel", self.cancel_build_mode, "#2d3f5f"),
            ("Shield", self.trigger_shield_pulse, "#26506f"),
            ("Early Wave", self.send_wave_early, "#3f5f2d"),
            ("Pause", self.toggle_pause, "#2f5a67"),
            ("Restart", self.restart_game, "#6e2c3a"),
        ]
        for label, command, bg in utility_buttons:
            tk.Button(
                utility_frame,
                text=label,
                command=command,
                bg=bg,
                fg="#eef4ff",
                activebackground=blend_color(bg, "#ffffff", 0.18),
                relief=tk.FLAT,
                font=("Segoe UI", 8, "bold"),
                pady=6,
            ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)

        hotkeys = "Hotkeys: 1/2/3 weapons | U/M/T/X tower ops | J/K/L/O/I operator | E orbital | Q shield | P pause"
        tk.Label(
            self.panel,
            text=hotkeys,
            bg="#111d2f",
            fg="#97b4d7",
            font=("Segoe UI", 8),
            justify="left",
            anchor="w",
            wraplength=PANEL_WIDTH - 32,
        ).pack(fill=tk.X, padx=16, pady=(8, 0))

        notice = tk.Label(
            self.panel,
            textvariable=self.notice_var,
            bg="#111d2f",
            fg="#fbe5a4",
            font=("Segoe UI", 9, "bold"),
            justify="left",
            anchor="nw",
            wraplength=PANEL_WIDTH - 32,
        )
        notice.pack(fill=tk.X, padx=16, pady=(8, 0))

    def load_progress(self) -> None:
        try:
            progress = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            progress = {}
        self.best_score = int(progress.get("best_score", 0))
        self.best_wave = int(progress.get("best_wave", 0))

    def save_progress(self) -> None:
        data = {"best_score": self.best_score, "best_wave": self.best_wave}
        try:
            SAVE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def sync_best_run(self) -> None:
        changed = False
        if self.score > self.best_score:
            self.best_score = self.score
            changed = True
        if self.wave > self.best_wave:
            self.best_wave = self.wave
            changed = True
        if changed:
            self.save_progress()

    def add_tower_button(self, kind: str) -> None:
        data = TOWER_TYPES[kind]
        button_bg = blend_color("#16273d", data["tower_color"], 0.24)
        active_bg = blend_color("#203149", data["tower_color"], 0.38)
        border = blend_color(data["accent"], "#ffffff", 0.15)
        text = (
            f"{data['label']}   ${data['cost']}\n"
            f"{data['role']}\n"
            f"Range {data['range']}  Damage {data['damage']}"
        )
        button = tk.Button(
            self.panel,
            text=text,
            command=lambda tower_kind=kind: self.select_tower(tower_kind),
            bg=button_bg,
            fg="#eef4ff",
            activebackground=active_bg,
            justify="left",
            anchor="w",
            relief=tk.FLAT,
            padx=10,
            pady=7,
            font=("Segoe UI", 8, "bold"),
            highlightthickness=1,
            highlightbackground=border,
            activeforeground="#ffffff",
        )
        button.pack(fill=tk.X, padx=16, pady=4)
        self.buttons[kind] = button

    def bind_inputs(self) -> None:
        self.root.bind("<KeyPress>", self.on_key_press)
        self.root.bind("<KeyRelease>", self.on_key_release)
        self.root.bind("<Button-3>", self.on_right_click)
        self.root.bind("<Motion>", self.on_mouse_move)
        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<ButtonRelease-1>", self.on_left_release)
        self.canvas.focus_set()

    def select_tower(self, kind: str) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation before building.")
            return
        self.selected_tower = kind
        self.selected_cell_index = None
        self.notice_var.set(f"Selected {TOWER_TYPES[kind]['label']}. Click a glowing grid cell.")
        self.update_ui()

    def cancel_build_mode(self) -> None:
        self.selected_tower = None
        self.update_ui()

    def get_tower_by_cell(self, cell_index: int | None) -> Tower | None:
        if cell_index is None:
            return None
        for tower in self.towers:
            if tower.cell_index == cell_index:
                return tower
        return None

    def get_tower_stats(self, tower: Tower) -> dict[str, float | int | str]:
        base = TOWER_TYPES[tower.kind].copy()
        level_bonus = tower.level - 1
        base["damage"] = round(base["damage"] * (1.0 + 0.58 * level_bonus), 1)
        base["range"] = int(base["range"] + 16 * level_bonus)
        base["cooldown"] = max(0.18, base["cooldown"] * (0.95 ** level_bonus))
        base["upgrade_cost"] = int(TOWER_TYPES[tower.kind]["cost"] * (0.78 + 0.44 * tower.level))
        base["merge_cost"] = int(24 * tower.level)
        base["size"] = 9 + level_bonus * 1.1
        if "slow_duration" in base:
            base["slow_duration"] = base["slow_duration"] + 0.25 * level_bonus
            base["slow_factor"] = max(0.26, float(base["slow_factor"]) - 0.06 * level_bonus)
        if "splash_radius" in base:
            base["splash_radius"] = base["splash_radius"] + 8 * level_bonus
        if tower.kind == "blaster":
            base["burst_count"] = 1 + (1 if tower.level >= 3 else 0)
            base["crit_chance"] = 0.08 + level_bonus * 0.04
        elif tower.kind == "sniper":
            base["pierce"] = max(0, tower.level - 1)
        elif tower.kind == "rocket":
            base["burn_dps"] = 8 + level_bonus * 5
            base["burn_duration"] = 1.2 + level_bonus * 0.35
        elif tower.kind == "tesla":
            base["chain_count"] = int(base.get("chain_count", 3)) + level_bonus
        elif tower.kind == "laser":
            base["ramp_rate"] = 0.32 + level_bonus * 0.08
            base["burn_dps"] = 3 + level_bonus * 2
            base["burn_duration"] = 0.9 + level_bonus * 0.15
        return base

    def get_tower_sell_value(self, tower: Tower) -> int:
        invested = TOWER_TYPES[tower.kind]["cost"]
        for level in range(1, tower.level):
            invested += int(TOWER_TYPES[tower.kind]["cost"] * (0.78 + 0.44 * level))
        return max(20, int(invested * 0.68))

    def get_player_speed(self) -> float:
        return self.player_base_speed + (self.player_upgrades["mobility"] - 1) * 26

    def get_player_weapon_stats(self, weapon_kind: str | None = None) -> dict[str, float | int | str]:
        kind = weapon_kind or self.current_weapon
        data = PLAYER_WEAPONS[kind].copy()
        damage_bonus = self.player_upgrades["damage"] - 1
        cadence_bonus = self.player_upgrades["cadence"] - 1
        toxin_bonus = self.player_upgrades["toxin"] - 1
        if kind == "rifle":
            data["damage"] = data["damage"] + damage_bonus * 4
            data["cooldown"] = max(0.08, data["cooldown"] * (0.92 ** cadence_bonus))
            data["speed"] = data["speed"] + cadence_bonus * 24
        elif kind == "shotgun":
            data["damage"] = data["damage"] + damage_bonus * 3
            data["cooldown"] = max(0.30, data["cooldown"] * (0.93 ** cadence_bonus))
            data["speed"] = data["speed"] + cadence_bonus * 16
        else:
            data["damage"] = data["damage"] + damage_bonus * 2
            data["cooldown"] = max(0.12, data["cooldown"] * (0.93 ** cadence_bonus))
            data["speed"] = data["speed"] + cadence_bonus * 18
            data["poison_dps"] = data["poison_dps"] + toxin_bonus * 4
            data["poison_duration"] = data["poison_duration"] + toxin_bonus * 0.45
        return data

    def upgrade_selected_tower(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation to modify platforms.")
            return
        tower = self.get_tower_by_cell(self.selected_cell_index)
        if tower is None:
            self.notice_var.set("Select a built platform first.")
            return
        if tower.level >= 4:
            self.notice_var.set("This platform is already at max level.")
            return
        stats = self.get_tower_stats(tower)
        cost = int(stats["upgrade_cost"])
        if self.gold < cost:
            self.notice_var.set("Not enough gold to upgrade this platform.")
            return

        self.gold -= cost
        tower.level += 1
        tower.cooldown_left = 0.0
        self.spawn_burst(tower.x, tower.y, TOWER_TYPES[tower.kind]["accent"], count=14, speed=135)
        self.spawn_shockwave(tower.x, tower.y, TOWER_TYPES[tower.kind]["accent"], radius=10, growth=150, life=0.4,
                             width=4)
        self.notice_var.set(f"{TOWER_TYPES[tower.kind]['label']} upgraded to level {tower.level}.")
        self.update_ui()

    def merge_selected_tower(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation to modify platforms.")
            return
        tower = self.get_tower_by_cell(self.selected_cell_index)
        if tower is None:
            self.notice_var.set("Select a platform to merge.")
            return
        if tower.level >= 4:
            self.notice_var.set("Max-level platforms cannot merge further.")
            return

        stats = self.get_tower_stats(tower)
        cost = int(stats["merge_cost"])
        if self.gold < cost:
            self.notice_var.set("Not enough gold to stabilize the merge.")
            return

        partners = [
            other
            for other in self.towers
            if other is not tower
               and other.kind == tower.kind
               and other.level == tower.level
               and distance((tower.x, tower.y), (other.x, other.y)) <= BUILD_CELL_SIZE * 1.6
        ]
        if not partners:
            self.notice_var.set("Merge needs an adjacent platform with the same type and level.")
            return

        partner = min(partners, key=lambda other: distance((tower.x, tower.y), (other.x, other.y)))
        self.gold -= cost
        self.towers.remove(partner)
        self.occupied_pads.discard(partner.cell_index)
        tower.level += 1
        tower.cooldown_left = 0.0
        self.spawn_burst(partner.x, partner.y, TOWER_TYPES[tower.kind]["accent"], count=8, speed=110)
        self.spawn_shockwave(tower.x, tower.y, TOWER_TYPES[tower.kind]["accent"], radius=14, growth=170, life=0.48,
                             width=4)
        self.notice_var.set(f"Merged into {TOWER_TYPES[tower.kind]['label']} level {tower.level}.")
        self.update_ui()

    def cycle_selected_tower_target_mode(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation to modify platforms.")
            return
        tower = self.get_tower_by_cell(self.selected_cell_index)
        if tower is None:
            self.notice_var.set("Select a platform to change its target mode.")
            return
        mode_index = TARGET_MODES.index(tower.target_mode)
        tower.target_mode = TARGET_MODES[(mode_index + 1) % len(TARGET_MODES)]
        self.notice_var.set(
            f"{TOWER_TYPES[tower.kind]['label']} target mode: {TARGET_MODE_LABELS[tower.target_mode]}."
        )
        self.update_ui()

    def sell_selected_tower(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation to modify platforms.")
            return
        tower = self.get_tower_by_cell(self.selected_cell_index)
        if tower is None:
            self.notice_var.set("Select a built platform first.")
            return
        refund = self.get_tower_sell_value(tower)
        self.gold += refund
        self.spawn_burst(tower.x, tower.y, "#ffd8a8", count=14, speed=120)
        self.spawn_shockwave(tower.x, tower.y, "#ffd8a8", radius=10, growth=120, life=0.3, width=3)
        self.towers.remove(tower)
        self.occupied_pads.discard(tower.cell_index)
        self.selected_cell_index = None
        self.notice_var.set(f"Platform recycled for ${refund}.")
        self.update_ui()

    def upgrade_player(self, stat: str) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation to upgrade the operator.")
            return
        labels = {
            "damage": "Firepower",
            "cadence": "Cadence",
            "mobility": "Mobility",
            "toxin": "Toxin",
        }
        if stat not in self.player_upgrades:
            return
        if self.player_upgrades[stat] >= 5:
            self.notice_var.set(f"{labels[stat]} is already maxed.")
            return

        cost = 38 + self.player_upgrades[stat] * 34
        if self.gold < cost:
            self.notice_var.set(f"Need ${cost} to upgrade {labels[stat].lower()}.")
            return

        self.gold -= cost
        self.player_upgrades[stat] += 1
        accent = "#8bd7ff" if stat != "toxin" else "#68ff8e"
        self.spawn_shockwave(self.player_x, self.player_y, accent, radius=12, growth=160, life=0.34, width=4)
        self.spawn_burst(self.player_x, self.player_y, accent, count=10, speed=90)
        self.notice_var.set(f"Operator {labels[stat]} upgraded to Mk {self.player_upgrades[stat]}.")
        self.update_ui()

    def fuse_operator(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation to run operator fusion.")
            return
        fusion_tracks = ["damage", "cadence", "mobility"] if self.current_weapon == "rifle" else ["damage", "toxin",
                                                                                                  "mobility"]
        if all(self.player_upgrades[track] >= 5 for track in fusion_tracks):
            self.notice_var.set("Operator fusion for this loadout is already maxed.")
            return

        cost = 120 + sum(self.player_upgrades[track] for track in fusion_tracks) * 18
        if self.gold < cost:
            self.notice_var.set(f"Need ${cost} to run operator fusion.")
            return

        self.gold -= cost
        for track in fusion_tracks:
            if self.player_upgrades[track] < 5:
                self.player_upgrades[track] += 1
        accent = PLAYER_WEAPONS[self.current_weapon]["accent"]
        self.weapon_swap_timer = 1.1
        self.spawn_shockwave(self.player_x, self.player_y, accent, radius=18, growth=220, life=0.55, width=5)
        self.spawn_burst(self.player_x, self.player_y, accent, count=18, speed=130)
        self.notice_var.set(f"Operator fusion completed for {PLAYER_WEAPONS[self.current_weapon]['label']}.")
        self.update_ui()

    def send_wave_early(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation first.")
            return
        if self.pending_spawns == 0 and not self.game_over:
            self.wave_break = 0.0
            self.notice_var.set("Wave timer skipped.")
            self.update_ui()

    def switch_weapon(self, weapon_kind: str) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation before switching weapons.")
            return
        if weapon_kind not in PLAYER_WEAPONS or self.current_weapon == weapon_kind:
            return

        self.current_weapon = weapon_kind
        self.weapon_swap_timer = 0.95
        weapon = PLAYER_WEAPONS[weapon_kind]
        self.notice_var.set(f"{weapon['label']} online. {weapon['role']}.")
        self.spawn_shockwave(self.player_x, self.player_y, weapon["accent"], radius=12, growth=180, life=0.45, width=4)
        self.spawn_burst(self.player_x, self.player_y, weapon["accent"], count=12, speed=110)
        self.update_ui()

    def toggle_pause(self) -> None:
        if self.game_over:
            return
        self.paused = not self.paused
        self.notice_var.set("Simulation paused." if self.paused else "Simulation resumed.")
        self.last_frame_time = time.perf_counter()
        self.update_ui()

    def restart_game(self) -> None:
        self.keys_held.clear()
        self.mouse_down = False
        self.selected_tower = None
        self.selected_cell_index = None
        self.player_x = 120.0
        self.player_y = 120.0
        self.player_cooldown = 0.0
        self.player_facing = 0.0
        self.current_weapon = "rifle"
        self.weapon_swap_timer = 0.0
        self.wave_banner_timer = 0.0
        self.wave_banner_text = ""
        self.paused = False
        self.wave_leaks = 0
        self.wave_bonus_paid = False
        self.player_upgrades = {
            "damage": 1,
            "cadence": 1,
            "mobility": 1,
            "toxin": 1,
        }
        self.gold = 170
        self.base_max_hp = BASE_MAX_HP
        self.base_hp = BASE_STARTING_HP
        self.score = 0
        self.wave = 0
        self.pending_spawns = 0
        self.wave_spawned = 0
        self.spawn_delay = 1.0
        self.wave_break = 1.5
        self.game_over = False
        self.enemies.clear()
        self.projectiles.clear()
        self.towers.clear()
        self.particles.clear()
        self.text_particles.clear()
        self.shockwaves.clear()
        self.lightning_chains.clear()
        self.occupied_pads.clear()
        self.screen_shake_time = 0.0
        self.screen_shake_duration = 0.0
        self.screen_shake_amp = 0.0
        self.orbital_strike_cooldown = 0.0
        self.orbital_strike_active = False
        self.orbital_strike_timer = 0.0
        self.shield_pulse_cooldown = 0.0
        self.shield_pulse_flash = 0.0
        self.next_enemy_id = 1
        self.spawned_enemy_buffer = None
        self.notice_var.set("New run started.")
        self.start_next_wave(initial=True)
        self.update_ui()

    def on_key_press(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        self.keys_held.add(key)
        if key == "r" and self.game_over:
            self.restart_game()
            return
        if key == "p":
            self.toggle_pause()
            return
        if self.paused:
            return
        if key == "1":
            self.switch_weapon("rifle")
        elif key == "2":
            self.switch_weapon("venom")
        elif key == "3":
            self.switch_weapon("shotgun")
        elif key == "e":
            self.trigger_orbital_strike()
        elif key == "q":
            self.trigger_shield_pulse()
        elif key == "u":
            self.upgrade_selected_tower()
        elif key == "m":
            self.merge_selected_tower()
        elif key == "t":
            self.cycle_selected_tower_target_mode()
        elif key == "x":
            self.sell_selected_tower()
        elif key == "j":
            self.upgrade_player("damage")
        elif key == "k":
            self.upgrade_player("cadence")
        elif key == "l":
            self.upgrade_player("mobility")
        elif key == "o":
            self.upgrade_player("toxin")
        elif key == "i":
            self.fuse_operator()

    def on_key_release(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        self.keys_held.discard(key)

    def on_mouse_move(self, event: tk.Event) -> None:
        x = clamp(event.x, 0, PLAYFIELD_WIDTH)
        y = clamp(event.y, 0, WINDOW_HEIGHT)
        self.mouse_pos = (x, y)

    def on_left_click(self, event: tk.Event) -> None:
        self.mouse_pos = (event.x, event.y)
        if self.game_over or self.paused:
            return
        if self.selected_tower:
            self.try_place_tower(event.x, event.y)
            return
        cell_index = self.find_build_pad(event.x, event.y)
        if cell_index is not None and cell_index in self.occupied_pads:
            self.selected_cell_index = cell_index
            tower = self.get_tower_by_cell(cell_index)
            if tower is not None:
                self.notice_var.set(f"Selected {TOWER_TYPES[tower.kind]['label']} level {tower.level}.")
            self.update_ui()
            return
        self.mouse_down = True
        self.fire_player_shot()

    def on_left_release(self, _event: tk.Event) -> None:
        self.mouse_down = False

    def on_right_click(self, _event: tk.Event) -> None:
        if self.paused:
            return
        if self.selected_tower is not None:
            self.cancel_build_mode()
        else:
            self.selected_cell_index = None
            self.update_ui()

    def try_place_tower(self, x: float, y: float) -> bool:
        if self.paused:
            self.notice_var.set("Resume the simulation before deploying platforms.")
            return False
        pad_index = self.find_build_pad(x, y)
        if pad_index is None:
            self.notice_var.set("Build mode active. Click a highlighted grid cell near the road.")
            return False
        if pad_index in self.occupied_pads:
            self.notice_var.set("That cell is already occupied.")
            return True

        kind = self.selected_tower
        if kind is None:
            return False

        data = TOWER_TYPES[kind]
        if self.gold < data["cost"]:
            self.notice_var.set("Not enough gold for that tower.")
            return True

        self.gold -= data["cost"]
        tower_x, tower_y = BUILD_CELLS[pad_index]
        self.towers.append(Tower(tower_x, tower_y, kind, cell_index=pad_index))
        self.occupied_pads.add(pad_index)
        self.selected_cell_index = pad_index
        self.selected_tower = None
        self.spawn_burst(tower_x, tower_y, data["accent"], count=10, speed=120)
        self.spawn_shockwave(tower_x, tower_y, data["accent"], radius=12, growth=150, life=0.35, width=3)
        self.notice_var.set(f"{data['label']} deployed.")
        self.update_ui()
        return True

    def find_build_pad(self, x: float, y: float) -> int | None:
        for index, (cell_x, cell_y) in enumerate(BUILD_CELLS):
            if abs(x - cell_x) <= BUILD_CELL_SNAP and abs(y - cell_y) <= BUILD_CELL_SNAP:
                return index
        return None

    def start_next_wave(self, initial: bool = False) -> None:
        self.wave += 1
        self.wave_spawned = 0
        self.pending_spawns = 6 + self.wave * 2
        self.spawn_delay = max(0.34, 0.9 - self.wave * 0.035)
        self.wave_break = 1.8 if initial else 0.0
        self.wave_leaks = 0
        self.wave_bonus_paid = False
        self.wave_banner_timer = 2.2
        self.wave_banner_text = f"WAVE {self.wave} // CONTAINMENT BREACH"
        self.spawn_shockwave(PATH_POINTS[0][0], PATH_POINTS[0][1], "#76ffd2", radius=10, growth=210, life=0.65, width=4)
        self.notice_var.set(f"Wave {self.wave} incoming.")
        self.sync_best_run()
        self.update_ui()

    def spawn_enemy(self) -> None:
        self.wave_spawned += 1
        variant = "swarm"

        # Boss spawn every 10 waves
        if self.wave % 10 == 0 and self.wave_spawned == 1:
            variant = "boss"
        elif self.wave >= 8 and self.wave_spawned % 8 == 0:
            variant = "splitter"
        elif self.wave >= 6 and self.wave_spawned % 6 == 0:
            variant = "warden"
        elif self.wave >= 7 and self.wave_spawned % 7 == 0:
            variant = "ghost"
        elif self.wave >= 5 and self.wave_spawned % 5 == 0:
            variant = "brute"
        elif self.wave >= 3 and self.wave_spawned % 3 == 0:
            variant = "swift"

        wave_hp = 24 + self.wave * 7
        wave_speed = 78 + self.wave * 2.5
        armor = 0.0
        shield = 0.0
        dodge_chance = 0.0
        spawn_on_death = 0
        spawn_kind = ""
        if variant == "swift":
            hp = wave_hp * 0.68
            speed = wave_speed * 1.45
            reward = 10
            radius = 11
            color = "#4fe3c1"
        elif variant == "brute":
            hp = wave_hp * 2.0
            speed = wave_speed * 0.74
            reward = 20
            radius = 16
            color = "#ff8e5d"
            armor = 2.8 + self.wave * 0.08
        elif variant == "ghost":
            hp = wave_hp * 0.85
            speed = wave_speed * 1.2
            reward = 18
            radius = 12
            color = "#b0c8ff"
            dodge_chance = 0.3
        elif variant == "warden":
            hp = wave_hp * 1.45
            speed = wave_speed * 0.93
            reward = 22
            radius = 15
            color = "#7ba0ff"
            armor = 1.8 + self.wave * 0.05
            shield = wave_hp * 0.9
        elif variant == "splitter":
            hp = wave_hp * 1.15
            speed = wave_speed * 1.02
            reward = 17
            radius = 14
            color = "#ffcf66"
            spawn_on_death = 2 + (1 if self.wave >= 12 else 0)
            spawn_kind = "swarm"
        elif variant == "boss":
            hp = wave_hp * 8.0
            speed = wave_speed * 0.55
            reward = 120
            radius = 28
            color = "#ff3366"
            armor = 3.8 + self.wave * 0.08
            shield = wave_hp * 1.7
        else:
            hp = wave_hp
            speed = wave_speed
            reward = 12
            radius = 13
            color = "#f7d66b"

        spawn_x, spawn_y = PATH_POINTS[0]
        enemy = Enemy(
            spawn_x,
            spawn_y,
            hp,
            hp,
            speed,
            reward,
            radius,
            color,
            variant,
            armor=armor,
            shield=shield,
            dodge_chance=dodge_chance,
            spawn_on_death=spawn_on_death,
            spawn_kind=spawn_kind,
            enemy_id=self.next_enemy_id,
        )
        self.next_enemy_id += 1
        if variant == "boss":
            enemy.boss_last_spawn_hp = hp
            self.trigger_screen_shake(10.0, 0.6)
            self.wave_banner_text = f"BOSS WAVE {self.wave} // CRITICAL THREAT"
            self.wave_banner_timer = 3.5
        self.enemies.append(enemy)
        self.spawn_burst(spawn_x, spawn_y, blend_color(color, "#b9fff0", 0.4), count=6, speed=75)

    def update_player(self, dt: float) -> None:
        move_x = 0.0
        move_y = 0.0
        if "w" in self.keys_held or "up" in self.keys_held:
            move_y -= 1.0
        if "s" in self.keys_held or "down" in self.keys_held:
            move_y += 1.0
        if "a" in self.keys_held or "left" in self.keys_held:
            move_x -= 1.0
        if "d" in self.keys_held or "right" in self.keys_held:
            move_x += 1.0

        norm_x, norm_y = normalize(move_x, move_y)
        player_speed = self.get_player_speed()
        self.player_x = clamp(self.player_x + norm_x * player_speed * dt, 20, PLAYFIELD_WIDTH - 20)
        self.player_y = clamp(self.player_y + norm_y * player_speed * dt, 20, WINDOW_HEIGHT - 20)

        aim_dx = self.mouse_pos[0] - self.player_x
        aim_dy = self.mouse_pos[1] - self.player_y
        if aim_dx or aim_dy:
            self.player_facing = math.atan2(aim_dy, aim_dx)

        self.player_cooldown = max(0.0, self.player_cooldown - dt)
        if self.mouse_down and self.selected_tower is None:
            self.fire_player_shot()

    def fire_player_shot(self) -> None:
        if self.player_cooldown > 0 or self.game_over:
            return

        dx = self.mouse_pos[0] - self.player_x
        dy = self.mouse_pos[1] - self.player_y
        nx, ny = normalize(dx, dy)
        if nx == 0 and ny == 0:
            return

        weapon = self.get_player_weapon_stats()
        base_angle = math.atan2(dy, dx)

        shots = []
        if weapon.get("is_shotgun"):
            for i in range(-2, 3):
                shots.append(base_angle + i * 0.18)
        else:
            angle = base_angle
            if self.current_weapon == "venom":
                angle += random.uniform(-0.08, 0.08)
            shots.append(angle)

        for angle in shots:
            nx = math.cos(angle)
            ny = math.sin(angle)
            muzzle_x = self.player_x + nx * 20
            muzzle_y = self.player_y + ny * 20
            self.projectiles.append(
                Projectile(
                    muzzle_x,
                    muzzle_y,
                    nx * weapon["speed"],
                    ny * weapon["speed"],
                    damage=weapon["damage"],
                    radius=weapon["radius"],
                    color=weapon["color"],
                    source="player",
                    life=0.5 if weapon.get("is_shotgun") else (1.05 if self.current_weapon == "venom" else 0.9),
                    trail_variant=weapon["trail_variant"],
                    phase=random.uniform(0.0, math.tau),
                    poison_dps=weapon.get("poison_dps", 0.0),
                    poison_duration=weapon.get("poison_duration", 0.0),
                )
            )
        self.player_cooldown = weapon["cooldown"]
        self.spawn_burst(muzzle_x, muzzle_y, weapon["accent"],
                         count=14 if weapon.get("is_shotgun") else (7 if self.current_weapon == "venom" else 4),
                         speed=120 if weapon.get("is_shotgun") else 85)
        self.spawn_shockwave(
            muzzle_x,
            muzzle_y,
            weapon["accent"],
            radius=6 if self.current_weapon == "venom" else 4,
            growth=115 if self.current_weapon == "venom" else 90,
            life=0.26 if self.current_weapon == "venom" else 0.18,
            width=3,
        )

    def update_towers(self, dt: float) -> None:
        for tower in self.towers:
            tower.update(dt)
            target = self.find_tower_target(tower)
            if tower.kind == "laser":
                if target is not None:
                    tower.beam_charge = min(1.75, tower.beam_charge + dt * 0.9)
                else:
                    tower.beam_charge = max(0.0, tower.beam_charge - dt * 1.4)
            if target is not None:
                tower.barrel_angle = math.atan2(target.y - tower.y, target.x - tower.x)
            if target is None:
                continue

            data = self.get_tower_stats(tower)
            if tower.kind == "laser":
                ramp_multiplier = 1.0 + tower.beam_charge * float(data["ramp_rate"])
                damage = float(data["damage"]) * ramp_multiplier * dt
                self.apply_damage(
                    target,
                    damage,
                    str(data["bullet_color"]),
                    source=tower.kind,
                    ignore_armor=True,
                    burn_dps=float(data["burn_dps"]),
                    burn_duration=float(data["burn_duration"]),
                    show_text=False,
                )
                if random.random() < 0.15:
                    self.trigger_damage_text(
                        target.x,
                        target.y - 12,
                        int(float(data["damage"]) * ramp_multiplier * 4),
                        str(data["bullet_color"]),
                    )
                if random.random() < 0.2:
                    self.spawn_burst(target.x, target.y, str(data["accent"]), count=1, speed=50)
                self.lightning_chains.append(
                    LightningChain([(tower.x, tower.y), (target.x, target.y)], str(data["bullet_color"]), life=0.08,
                                   max_life=0.08))
                continue

            if tower.cooldown_left > 0:
                continue

            if tower.kind == "tesla":
                hits = self.chain_lightning(target, int(data.get("chain_count", 3)), int(data["range"]))
                if hits:
                    points = [(tower.x, tower.y)] + [(enemy.x, enemy.y) for enemy in hits if enemy in self.enemies]
                    self.lightning_chains.append(
                        LightningChain(points, str(data["bullet_color"]), life=0.25, max_life=0.25)
                    )
                    current_damage = float(data["damage"])
                    for hit_enemy in hits:
                        self.apply_damage(
                            hit_enemy,
                            current_damage,
                            str(data["bullet_color"]),
                            source=tower.kind,
                            ignore_armor=True,
                        )
                        self.spawn_burst(hit_enemy.x, hit_enemy.y, str(data["accent"]), count=3, speed=60)
                        current_damage *= 0.65
                tower.cooldown_left = float(data["cooldown"])
                self.spawn_burst(tower.x, tower.y, str(data["accent"]), count=4, speed=85)
                continue

            dx = target.x - tower.x
            dy = target.y - tower.y
            projectile_radius = 7 if tower.kind == "rocket" else 5 if tower.kind == "sniper" else 4
            base_angle = math.atan2(dy, dx)
            shot_angles = [base_angle]
            if tower.kind == "blaster" and int(data.get("burst_count", 1)) > 1:
                shot_angles = [base_angle - 0.06, base_angle + 0.06]
            for shot_angle in shot_angles:
                damage = float(data["damage"])
                if tower.kind == "blaster" and random.random() < float(data.get("crit_chance", 0.0)):
                    damage *= 1.75
                shot_nx = math.cos(shot_angle)
                shot_ny = math.sin(shot_angle)
                self.projectiles.append(
                    Projectile(
                        tower.x,
                        tower.y,
                        shot_nx * float(data["bullet_speed"]),
                        shot_ny * float(data["bullet_speed"]),
                        damage=damage,
                        radius=projectile_radius,
                        color=str(data["bullet_color"]),
                        source=tower.kind,
                        life=1.7 if tower.kind == "rocket" else 1.4,
                        trail_variant=str(data.get("trail_variant", tower.kind)),
                        splash_radius=float(data.get("splash_radius", 0.0)),
                        slow_factor=float(data.get("slow_factor", 1.0)),
                        slow_duration=float(data.get("slow_duration", 0.0)),
                        burn_dps=float(data.get("burn_dps", 0.0)),
                        burn_duration=float(data.get("burn_duration", 0.0)),
                        pierce=int(data.get("pierce", 0)),
                        ignore_armor=tower.kind == "sniper",
                    )
                )
            tower.cooldown_left = float(data["cooldown"])
            self.spawn_burst(tower.x, tower.y, str(data["accent"]), count=4, speed=85)

    def chain_lightning(self, initial_target: Enemy, max_chains: int, radius: int) -> list[Enemy]:
        result = [initial_target]
        current_target = initial_target
        for _ in range(max_chains - 1):
            candidates = [e for e in self.enemies if
                          e not in result and e.hp > 0 and distance((current_target.x, current_target.y),
                                                                    (e.x, e.y)) <= radius]
            if not candidates:
                break
            next_target = min(candidates, key=lambda e: distance((current_target.x, current_target.y), (e.x, e.y)))
            result.append(next_target)
            current_target = next_target
        return result

    def trigger_orbital_strike(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation before calling an orbital strike.")
            return
        if self.orbital_strike_cooldown > 0 or self.game_over:
            self.notice_var.set(f"Orbital Strike on cooldown ({self.orbital_strike_cooldown:.1f}s)")
            return
        self.orbital_strike_cooldown = 30.0
        self.orbital_strike_active = True
        self.orbital_strike_timer = 1.8
        self.orbital_strike_pos = self.mouse_pos
        self.notice_var.set("Orbital Strike coordinates locked. Impact imminent.")
        self.update_ui()

    def trigger_shield_pulse(self) -> None:
        if self.paused:
            self.notice_var.set("Resume the simulation before charging Shield Pulse.")
            return
        if self.game_over:
            return
        if self.shield_pulse_cooldown > 0:
            self.notice_var.set(f"Shield Pulse recharging ({self.shield_pulse_cooldown:.1f}s).")
            return

        core_x, core_y = PATH_POINTS[-1]
        affected_enemies = [
            enemy
            for enemy in self.enemies
            if distance((core_x, core_y), (enemy.x, enemy.y)) <= SHIELD_PULSE_RADIUS
        ]
        repair_amount = min(SHIELD_PULSE_REPAIR, self.base_max_hp - self.base_hp)
        if repair_amount <= 0 and not affected_enemies:
            self.notice_var.set("Shield Pulse is ready, but there is nothing near the core to stabilize.")
            return

        self.base_hp += repair_amount
        self.shield_pulse_cooldown = SHIELD_PULSE_COOLDOWN
        self.shield_pulse_flash = 1.35
        self.trigger_screen_shake(5.0, 0.35)
        self.spawn_burst(core_x, core_y, "#aee6ff", count=32, speed=210)
        self.spawn_shockwave(core_x, core_y, "#aee6ff", radius=20, growth=430, life=0.9, width=6)
        self.spawn_shockwave(core_x, core_y, "#f4fbff", radius=44, growth=250, life=0.65, width=3)

        if repair_amount > 0:
            self.trigger_damage_text(core_x, core_y - 42, f"+{repair_amount} HP", "#aee6ff")

        for enemy in affected_enemies:
            enemy.apply_slow(SHIELD_PULSE_SLOW_FACTOR, SHIELD_PULSE_SLOW_DURATION)
            if enemy.shield > 0:
                shield_strip = min(enemy.shield, max(6.0, enemy.max_hp * SHIELD_PULSE_SHIELD_STRIP_RATIO))
                enemy.shield -= shield_strip
                self.trigger_damage_text(enemy.x, enemy.y - 24, "SHIELD", "#aee6ff")
            if random.random() < 0.75:
                self.spawn_burst(enemy.x, enemy.y, "#aee6ff", count=4, speed=75)

        notice = f"Shield Pulse restored {repair_amount} HP"
        if affected_enemies:
            notice += f" and slowed {len(affected_enemies)} threats"
        self.notice_var.set(notice + ".")
        self.update_ui()

    def trigger_damage_text(self, x: float, y: float, amount: int | str, color: str) -> None:
        if isinstance(amount, int) and amount <= 0:
            return
        text = str(amount)
        self.text_particles.append(TextParticle(x, y, text, color, life=0.65, max_life=0.65, vy=-32.0))

    def trigger_screen_shake(self, amp: float, duration: float) -> None:
        self.screen_shake_amp = max(self.screen_shake_amp, amp)
        self.screen_shake_time = max(self.screen_shake_time, duration)
        self.screen_shake_duration = max(self.screen_shake_duration, duration)

    def apply_damage(
            self,
            enemy: Enemy,
            amount: float,
            color: str,
            source: str,
            *,
            slow_factor: float = 1.0,
            slow_duration: float = 0.0,
            poison_dps: float = 0.0,
            poison_duration: float = 0.0,
            burn_dps: float = 0.0,
            burn_duration: float = 0.0,
            ignore_armor: bool = False,
            show_text: bool = True,
    ) -> bool:
        if enemy not in self.enemies or amount <= 0:
            return False

        enemy.hit_flash = 0.12
        remaining = amount
        if enemy.shield > 0:
            absorbed = min(enemy.shield, remaining)
            enemy.shield -= absorbed
            remaining -= absorbed
            if absorbed > 0 and show_text and random.random() < 0.35:
                self.trigger_damage_text(enemy.x, enemy.y - 20, "SHIELD", "#9fc7ff")

        dealt = remaining
        if remaining > 0 and not ignore_armor:
            dealt = max(0.6, remaining - enemy.armor)
        if dealt > 0:
            enemy.hp -= dealt
            if show_text:
                self.trigger_damage_text(enemy.x, enemy.y - 12, int(dealt), color)
        elif show_text:
            self.trigger_damage_text(enemy.x, enemy.y - 12, "BLOCK", "#d7e6ff")

        if slow_duration > 0:
            enemy.apply_slow(slow_factor, slow_duration)
        if poison_duration > 0:
            enemy.apply_poison(poison_dps, poison_duration)
        if burn_duration > 0:
            enemy.apply_burn(burn_dps, burn_duration)

        if enemy.hp <= 0:
            self.destroy_enemy(enemy, source=source)
            return True
        return False

    def find_tower_target(self, tower: Tower) -> Enemy | None:
        tower_range = int(self.get_tower_stats(tower)["range"])
        candidates = [enemy for enemy in self.enemies if
                      distance((tower.x, tower.y), (enemy.x, enemy.y)) <= tower_range]
        if not candidates:
            return None
        if tower.target_mode == "strong":
            return max(candidates, key=lambda enemy: enemy.hp + enemy.shield + enemy.armor * 10.0)
        if tower.target_mode == "last":
            return min(candidates, key=lambda enemy: enemy.progress_value())
        return max(candidates, key=lambda enemy: enemy.progress_value())

    def update_enemies(self, dt: float) -> None:
        survivors: list[Enemy] = []
        new_minions: list[Enemy] = []
        self.spawned_enemy_buffer = []
        for enemy in list(self.enemies):
            reached_goal = enemy.update(dt)
            if enemy.boss_last_spawn_hp > 0:
                hp_lost = enemy.boss_last_spawn_hp - enemy.hp
                if hp_lost >= enemy.max_hp * 0.25 and enemy.hp > 0:
                    enemy.boss_last_spawn_hp = enemy.hp
                    self.spawn_shockwave(enemy.x, enemy.y, "#ff3366", radius=25, growth=180, life=0.5, width=5)
                    self.trigger_screen_shake(8.0, 0.4)
                    for _ in range(3):
                        minion_angle = random.uniform(0, math.tau)
                        minion_x = enemy.x + math.cos(minion_angle) * 30
                        minion_y = enemy.y + math.sin(minion_angle) * 30
                        new_minions.append(
                            Enemy(
                                minion_x,
                                minion_y,
                                enemy.max_hp * 0.05,
                                enemy.max_hp * 0.05,
                                enemy.speed * 1.8,
                                5,
                                9,
                                "#ff88aa",
                                "swift",
                                enemy.path_index,
                                enemy_id=self.next_enemy_id,
                            )
                        )
                        self.next_enemy_id += 1
            if enemy.poison_timer > 0 and random.random() < dt * 11:
                poison_color = blend_color(enemy.color, "#7dff8c", 0.55)
                self.spawn_burst(enemy.x, enemy.y, poison_color, count=2, speed=35)
            if enemy.burn_timer > 0 and random.random() < dt * 14:
                ember = blend_color(enemy.color, "#ffbb55", 0.72)
                self.spawn_burst(enemy.x, enemy.y, ember, count=2, speed=30)
            if reached_goal:
                self.base_hp -= 1
                self.wave_leaks += 1
                self.spawn_burst(enemy.x, enemy.y, "#ff6b6b", count=14, speed=120)
                self.spawn_shockwave(enemy.x, enemy.y, "#ff8c8c", radius=8, growth=120, life=0.35, width=3)
                if self.base_hp <= 0:
                    self.game_over = True
                    self.sync_best_run()
                    self.notice_var.set("Base destroyed. Press R or click Restart.")
                continue
            if enemy.hp <= 0:
                self.destroy_enemy(enemy, source="status")
                continue
            survivors.append(enemy)
        self.enemies = survivors + new_minions + self.spawned_enemy_buffer
        self.spawned_enemy_buffer = None

    def update_projectiles(self, dt: float) -> None:
        active: list[Projectile] = []
        for projectile in self.projectiles:
            if not projectile.update(dt):
                continue
            hit_enemy = self.find_projectile_hit(projectile)
            if hit_enemy is None:
                active.append(projectile)
                continue

            affected_targets = [hit_enemy]
            if projectile.splash_radius > 0:
                affected_targets = [
                    enemy
                    for enemy in self.enemies
                    if distance((projectile.x, projectile.y), (enemy.x, enemy.y)) <= projectile.splash_radius
                ]
            for target in affected_targets:
                projectile.hit_targets.add(target.enemy_id)
                self.apply_damage(
                    target,
                    projectile.damage,
                    projectile.color,
                    source=projectile.source,
                    slow_factor=projectile.slow_factor,
                    slow_duration=projectile.slow_duration,
                    poison_dps=projectile.poison_dps,
                    poison_duration=projectile.poison_duration,
                    burn_dps=projectile.burn_dps,
                    burn_duration=projectile.burn_duration,
                    ignore_armor=projectile.ignore_armor,
                )
            self.spawn_burst(projectile.x, projectile.y, projectile.color, count=5, speed=70)
            self.spawn_shockwave(
                projectile.x,
                projectile.y,
                projectile.color,
                radius=max(7, projectile.splash_radius * 0.45),
                growth=135 if projectile.poison_duration > 0 or projectile.splash_radius > 0 else 90,
                life=0.33 if projectile.poison_duration > 0 or projectile.splash_radius > 0 else 0.22,
                width=3,
            )
            if projectile.pierce > 0 and projectile.splash_radius == 0:
                projectile.pierce -= 1
                projectile.x += projectile.vx * dt * 1.4
                projectile.y += projectile.vy * dt * 1.4
                active.append(projectile)
        self.projectiles = active

    def find_projectile_hit(self, projectile: Projectile) -> Enemy | None:
        for enemy in self.enemies:
            if enemy.enemy_id in projectile.hit_targets:
                continue
            if distance((projectile.x, projectile.y), (enemy.x, enemy.y)) <= projectile.radius + enemy.radius:
                if enemy.dodge_chance > 0 and projectile.splash_radius == 0 and random.random() < enemy.dodge_chance:
                    self.trigger_damage_text(enemy.x, enemy.y - 12, "DODGE", "#a8d8ff")
                    projectile.hit_targets.add(enemy.enemy_id)
                    continue
                return enemy
        return None

    def destroy_enemy(self, target: Enemy, source: str = "tower") -> None:
        if target not in self.enemies:
            return
        self.enemies.remove(target)
        self.gold += target.reward
        self.score += target.reward * 3
        if source == "player":
            bonus = 2 if target.kind in ("brute", "warden", "boss") else 1
            self.gold += bonus
            self.trigger_damage_text(target.x, target.y - 24, f"+${bonus}", "#ffe180")
        self.sync_best_run()
        burst_color = blend_color(target.color, "#7dff8c", 0.45) if target.poison_timer > 0 else target.color
        if target.spawn_on_death > 0 and target.spawn_kind and not self.game_over:
            self.spawn_split_enemies(target)
        if target.kind == "boss":
            self.trigger_screen_shake(14.0, 0.7)
            self.spawn_burst(target.x, target.y, burst_color, count=40, speed=280)
            self.spawn_shockwave(target.x, target.y, "#ffe180", radius=20, growth=350, life=0.8, width=6)
        else:
            self.spawn_burst(target.x, target.y, burst_color, count=16, speed=170)
        self.spawn_shockwave(target.x, target.y, burst_color, radius=10, growth=180, life=0.42, width=4)

    def spawn_split_enemies(self, target: Enemy) -> None:
        destination = self.spawned_enemy_buffer if self.spawned_enemy_buffer is not None else self.enemies
        for _ in range(target.spawn_on_death):
            angle = random.uniform(0, math.tau)
            spawn_x = target.x + math.cos(angle) * 12
            spawn_y = target.y + math.sin(angle) * 12
            if target.spawn_kind == "swift":
                hp_multiplier = 0.22
                speed_multiplier = 1.6
                reward = 4
                radius = 8
                color = "#7ff1dc"
            else:
                hp_multiplier = 0.18
                speed_multiplier = 1.45
                reward = 3
                radius = 8
                color = "#ffd987"
            destination.append(
                Enemy(
                    spawn_x,
                    spawn_y,
                    max(8.0, target.max_hp * hp_multiplier),
                    max(8.0, target.max_hp * hp_multiplier),
                    target.speed * speed_multiplier,
                    reward,
                    radius,
                    color,
                    target.spawn_kind,
                    path_index=target.path_index,
                    enemy_id=self.next_enemy_id,
                )
            )
            self.next_enemy_id += 1
        self.spawn_burst(target.x, target.y, "#fff0a8", count=10, speed=95)

    def update_particles(self, dt: float) -> None:
        self.particles = [particle for particle in self.particles if particle.update(dt)]
        self.text_particles = [tp for tp in self.text_particles if tp.update(dt)]

    def update_shockwaves(self, dt: float) -> None:
        self.shockwaves = [wave for wave in self.shockwaves if wave.update(dt)]
        self.lightning_chains = [lc for lc in self.lightning_chains if lc.update(dt)]

    def spawn_shockwave(
            self,
            x: float,
            y: float,
            color: str,
            radius: float,
            growth: float,
            life: float,
            width: float = 3.0,
    ) -> None:
        self.shockwaves.append(Shockwave(x, y, radius, growth, life, color, width))

    def spawn_burst(self, x: float, y: float, color: str, count: int, speed: float) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            impulse = random.uniform(speed * 0.4, speed)
            self.particles.append(
                Particle(
                    x,
                    y,
                    math.cos(angle) * impulse,
                    math.sin(angle) * impulse,
                    life=random.uniform(0.18, 0.45),
                    size=random.uniform(2.5, 5.0),
                    color=color,
                )
            )

    def update_waves(self, dt: float) -> None:
        if self.pending_spawns > 0:
            self.spawn_delay -= dt
            if self.spawn_delay <= 0:
                self.spawn_enemy()
                self.pending_spawns -= 1
                self.spawn_delay = max(0.34, 0.9 - self.wave * 0.035)
        elif not self.enemies and not self.game_over:
            if not self.wave_bonus_paid:
                clear_reward = 18 + self.wave * 5
                flawless_bonus = 14 + self.wave * 2 if self.wave_leaks == 0 else 0
                total_reward = clear_reward + flawless_bonus
                self.gold += total_reward
                notice = f"Wave {self.wave} cleared. +${total_reward}"
                if flawless_bonus:
                    notice += " (flawless bonus)"
                self.notice_var.set(notice)
                self.wave_bonus_paid = True
                self.wave_break = max(self.wave_break, 1.4)
            self.wave_break -= dt
            if self.wave_break <= 0:
                self.start_next_wave()

    def update_ui(self) -> None:
        self.stats_var.set(
            f"Base HP : {self.base_hp}/{self.base_max_hp}\n"
            f"Gold    : {self.gold}\n"
            f"Score   : {self.score}\n"
            f"Enemies : {len(self.enemies)}"
        )
        if self.pending_spawns > 0:
            wave_line = f"Wave {self.wave}\nSpawning: {self.pending_spawns} left"
        else:
            next_wave_in = max(0.0, self.wave_break)
            wave_line = f"Wave {self.wave}\nNext wave in: {next_wave_in:0.1f}s"
        self.wave_var.set(wave_line)

        if self.game_over:
            self.mode_var.set("Mode: GAME OVER")
        elif self.paused:
            self.mode_var.set("Mode: PAUSED")
        elif self.selected_tower:
            data = TOWER_TYPES[self.selected_tower]
            self.mode_var.set(f"Mode: Build {data['label']} (${data['cost']})")
        elif self.selected_cell_index is not None:
            tower = self.get_tower_by_cell(self.selected_cell_index)
            if tower is not None:
                self.mode_var.set(f"Mode: Selected {TOWER_TYPES[tower.kind]['label']} L{tower.level}")
            else:
                self.mode_var.set("Mode: Combat")
        else:
            self.mode_var.set("Mode: Combat")

        weapon = self.get_player_weapon_stats()
        orbital_state = "Ready" if self.orbital_strike_cooldown <= 0 else f"{self.orbital_strike_cooldown:0.0f}s"
        shield_state = "Ready" if self.shield_pulse_cooldown <= 0 else f"{self.shield_pulse_cooldown:0.0f}s"
        self.weapon_var.set(
            f"Weapon: {weapon['slot']} {weapon['label']}\n"
            f"Dmg {weapon['damage']} | CD {weapon['cooldown']:.2f}\n"
            f"E Orbital {orbital_state} | Q Shield {shield_state}"
        )

        tower = self.get_tower_by_cell(self.selected_cell_index)
        if tower is not None:
            stats = self.get_tower_stats(tower)
            self.selection_var.set(
                f"Selected: {stats['label']} L{tower.level}\n"
                f"Upg ${int(stats['upgrade_cost'])} | Merge ${int(stats['merge_cost'])} | "
                f"Sell ${self.get_tower_sell_value(tower)} | {TARGET_MODE_LABELS[tower.target_mode]}"
            )
        else:
            self.selection_var.set(
                f"Operator: D{self.player_upgrades['damage']} C{self.player_upgrades['cadence']} "
                f"M{self.player_upgrades['mobility']} T{self.player_upgrades['toxin']}\n"
                f"Speed {int(self.get_player_speed())} | Best {self.best_score}"
            )

        for kind, button in self.buttons.items():
            data = TOWER_TYPES[kind]
            base_bg = blend_color("#16273d", data["tower_color"], 0.24)
            selected_bg = blend_color("#243752", data["tower_color"], 0.55)
            if self.selected_tower == kind:
                button.configure(bg=selected_bg, activebackground=selected_bg)
            else:
                button.configure(bg=base_bg, activebackground=base_bg)

    def game_loop(self) -> None:
        now = time.perf_counter()
        dt = min(0.03, now - self.last_frame_time)
        self.last_frame_time = now
        if not self.paused:
            self.scene_time += dt
            self.weapon_swap_timer = max(0.0, self.weapon_swap_timer - dt)
            self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)
            self.orbital_strike_cooldown = max(0.0, self.orbital_strike_cooldown - dt)
            self.shield_pulse_cooldown = max(0.0, self.shield_pulse_cooldown - dt)
            self.shield_pulse_flash = max(0.0, self.shield_pulse_flash - dt)
            if self.screen_shake_time > 0:
                self.screen_shake_time = max(0.0, self.screen_shake_time - dt)
                if self.screen_shake_time == 0:
                    self.screen_shake_duration = 0.0
                    self.screen_shake_amp = 0.0

            if self.orbital_strike_active and not self.game_over:
                self.orbital_strike_timer -= dt
                if self.orbital_strike_timer <= 0:
                    self.orbital_strike_active = False
                    sx, sy = self.orbital_strike_pos
                    radius = 90
                    self.trigger_screen_shake(15.0, 0.8)
                    self.spawn_burst(sx, sy, "#ffe180", count=55, speed=350)
                    self.spawn_burst(sx, sy, "#ff8844", count=35, speed=200)
                    self.spawn_shockwave(sx, sy, "#fff0a0", radius=20, growth=400, life=0.9, width=7)
                    self.spawn_shockwave(sx, sy, "#ff9955", radius=10, growth=280, life=0.6, width=4)
                    hit_enemies = [e for e in self.enemies if distance((sx, sy), (e.x, e.y)) <= radius]
                    for e in hit_enemies:
                        dmg = 180 + self.wave * 8
                        self.apply_damage(e, dmg, "#ffe080", source="player", ignore_armor=True)

            if not self.game_over:
                self.update_waves(dt)
                self.update_player(dt)
                self.update_towers(dt)
                self.update_enemies(dt)
                self.update_projectiles(dt)
        if not self.paused:
            self.update_particles(dt)
            self.update_shockwaves(dt)
        self.update_ui()
        self.render()
        self.root.after(FPS_MS, self.game_loop)

    def draw_glow_disc(self, x: float, y: float, radius: float, color: str, layers: int = 4,
                       spread: float = 6.0) -> None:
        for layer in range(layers, 0, -1):
            glow_radius = radius + layer * spread
            tint = blend_color("#0b1320", color, 0.14 + layer * 0.05)
            self.canvas.create_oval(
                x - glow_radius,
                y - glow_radius,
                x + glow_radius,
                y + glow_radius,
                outline=tint,
                width=2,
            )

    def draw_soft_ring(
            self,
            x: float,
            y: float,
            radius: float,
            color: str,
            width: int = 2,
            layers: int = 2,
            gap: float = 7.0,
    ) -> None:
        for layer in range(layers):
            ring_radius = radius + layer * gap
            ring_color = blend_color("#102033", color, 0.45 - layer * 0.12)
            self.canvas.create_oval(
                x - ring_radius,
                y - ring_radius,
                x + ring_radius,
                y + ring_radius,
                outline=ring_color,
                width=max(1, width - layer),
            )

    def draw_tower_sprite(self, x: float, y: float, kind: str, angle: float, preview: bool = False,
                          level: int = 1) -> None:
        data = TOWER_TYPES[kind]
        core_size = 7 + level * 0.9
        platform_size = BUILD_CELL_SIZE * 0.44
        body_color = blend_color(data["tower_color"], "#f7fbff", 0.34 if preview else 0.08)
        accent = blend_color(data["accent"], "#ffffff", 0.25 if preview else 0.0)
        shadow_color = blend_color("#08111c", data["tower_color"], 0.18)
        nx = math.cos(angle)
        ny = math.sin(angle)
        px = math.cos(angle + math.pi / 2)
        py = math.sin(angle + math.pi / 2)

        self.canvas.create_rectangle(
            x - platform_size,
            y - platform_size + 6,
            x + platform_size,
            y + platform_size + 10,
            fill="#0b141f",
            outline="",
        )
        self.canvas.create_rectangle(
            x - platform_size,
            y - platform_size,
            x + platform_size,
            y + platform_size,
            fill=blend_color("#132334", data["tower_color"], 0.14),
            outline=blend_color("#2d4661", accent, 0.5),
            width=2,
        )
        self.draw_glow_disc(x, y, core_size + 2, accent, layers=2, spread=3)

        if kind == "blaster":
            self.canvas.create_oval(x - core_size, y - core_size, x + core_size, y + core_size, fill=body_color,
                                    outline=accent, width=2)
            self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill=accent, outline="")
            for side in (-1, 1):
                sx = x + px * 4.5 * side
                sy = y + py * 4.5 * side
                ex = sx + nx * 14
                ey = sy + ny * 14
                self.canvas.create_line(sx, sy, ex, ey, fill="#f9fbff", width=3, capstyle=tk.ROUND)
                self.canvas.create_line(ex, ey, ex + nx * 4, ey + ny * 4, fill=accent, width=2, capstyle=tk.ROUND)
        elif kind == "sniper":
            self.canvas.create_polygon(
                *polygon_points(x, y, core_size + 1, 6, rotation=math.pi / 6),
                fill=body_color,
                outline=accent,
                width=2,
            )
            self.canvas.create_line(x, y, x + nx * 20, y + ny * 20, fill="#f7fbff", width=4, capstyle=tk.ROUND)
            self.canvas.create_line(x + nx * 10, y + ny * 10, x + nx * 24, y + ny * 24, fill=accent, width=2,
                                    capstyle=tk.ROUND)
            lens_x = x + nx * 26
            lens_y = y + ny * 26
            self.canvas.create_oval(lens_x - 3, lens_y - 3, lens_x + 3, lens_y + 3, fill=accent, outline="")
        elif kind == "cryo":
            self.canvas.create_oval(x - core_size, y - core_size, x + core_size, y + core_size, fill=body_color,
                                    outline=accent, width=2)
            for branch_angle in (angle, angle + 2.1, angle - 2.1):
                fx = x + math.cos(branch_angle) * 10
                fy = y + math.sin(branch_angle) * 10
                tip_x = x + math.cos(branch_angle) * 18
                tip_y = y + math.sin(branch_angle) * 18
                left_x = fx + math.cos(branch_angle + math.pi / 2) * 3
                left_y = fy + math.sin(branch_angle + math.pi / 2) * 3
                right_x = fx + math.cos(branch_angle - math.pi / 2) * 3
                right_y = fy + math.sin(branch_angle - math.pi / 2) * 3
                self.canvas.create_polygon(left_x, left_y, tip_x, tip_y, right_x, right_y, fill=accent, outline="")
            self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#f7fbff", outline="")
            self.draw_soft_ring(x, y, core_size + 1, accent, width=1, layers=1)
        elif kind == "tesla":
            # Tesla coil: pulsing orb with electric spires
            pulse = 0.5 + 0.5 * math.sin(self.scene_time * 12.0)
            self.canvas.create_oval(x - core_size - 2, y - core_size - 2, x + core_size + 2, y + core_size + 2,
                                    fill=body_color, outline=accent, width=2)
            for spike in range(6):
                spike_angle = spike * (math.tau / 6) + self.scene_time * 4.5
                spike_len = 8 + pulse * 6
                sx2 = x + math.cos(spike_angle) * spike_len
                sy2 = y + math.sin(spike_angle) * spike_len
                self.canvas.create_line(x, y, sx2, sy2, fill=accent, width=2, capstyle=tk.ROUND)
            self.canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#ffffff", outline="")
            self.draw_glow_disc(x, y, core_size + 3, accent, layers=2, spread=4)
        elif kind == "laser":
            # Laser emitter: focused lens pointing forward
            eye_x = x + nx * (core_size + 4)
            eye_y = y + ny * (core_size + 4)
            self.canvas.create_rectangle(x - core_size, y - core_size, x + core_size, y + core_size, fill=body_color,
                                         outline=accent, width=2)
            self.canvas.create_line(x, y, eye_x, eye_y, fill="#ffffff", width=4, capstyle=tk.ROUND)
            self.canvas.create_oval(eye_x - 4, eye_y - 4, eye_x + 4, eye_y + 4, fill=accent, outline="#ffffff", width=1)
            self.draw_glow_disc(eye_x, eye_y, 5, accent, layers=3, spread=3)
        else:
            self.canvas.create_rectangle(x - 8, y - 8, x + 8, y + 8, fill=body_color, outline=accent, width=2)
            self.canvas.create_line(x - 8, y + 6, x + 8, y + 6, fill=accent, width=2)
            launcher_x = x + nx * 9
            launcher_y = y + ny * 9
            nose_x = x + nx * 19
            nose_y = y + ny * 19
            left_x = launcher_x + px * 4
            left_y = launcher_y + py * 4
            right_x = launcher_x - px * 4
            right_y = launcher_y - py * 4
            self.canvas.create_polygon(left_x, left_y, nose_x, nose_y, right_x, right_y, fill="#f7fbff", outline=accent)
            self.canvas.create_line(x - nx * 4, y - ny * 4, launcher_x, launcher_y, fill=accent, width=3,
                                    capstyle=tk.ROUND)

        for pip in range(level):
            pip_x = x - 8 + pip * 5
            self.canvas.create_oval(pip_x - 1.6, y + platform_size + 4, pip_x + 1.6, y + platform_size + 7.2,
                                    fill=accent, outline="")

    def draw_enemy_sprite(self, enemy: Enemy) -> None:
        if enemy.path_index < len(PATH_POINTS):
            target_x, target_y = PATH_POINTS[enemy.path_index]
            heading = math.atan2(target_y - enemy.y, target_x - enemy.x)
        else:
            heading = 0.0

        outline = "#fff7cf" if enemy.hit_flash > 0 else blend_color("#112031", enemy.color, 0.38)
        core = blend_color(enemy.color, "#ffffff", 0.2)
        shadow = blend_color("#09111b", enemy.color, 0.12)
        poison_active = enemy.poison_timer > 0
        burn_active = enemy.burn_timer > 0
        if poison_active:
            outline = blend_color(outline, "#7dff8c", 0.5)
            core = blend_color(core, "#7dff8c", 0.45)
        if burn_active:
            outline = blend_color(outline, "#ffb15e", 0.42)

        self.canvas.create_oval(
            enemy.x - enemy.radius,
            enemy.y - enemy.radius * 0.25,
            enemy.x + enemy.radius,
            enemy.y + enemy.radius * 1.35,
            fill=shadow,
            outline="",
        )
        if enemy.slow_timer > 0:
            self.draw_soft_ring(enemy.x, enemy.y, enemy.radius + 3, "#9ef6ef", width=2, layers=2, gap=5)
        if poison_active:
            toxic_color = blend_color(enemy.color, "#7dff8c", 0.65)
            self.draw_glow_disc(enemy.x, enemy.y, enemy.radius * 0.55, toxic_color, layers=2, spread=3)
            for orb in range(3):
                orb_angle = self.scene_time * 5.0 + orb * (math.tau / 3)
                orb_x = enemy.x + math.cos(orb_angle) * (enemy.radius + 6)
                orb_y = enemy.y + math.sin(orb_angle) * (enemy.radius + 6)
                self.canvas.create_oval(orb_x - 3, orb_y - 3, orb_x + 3, orb_y + 3, fill=toxic_color, outline="")
        if burn_active:
            ember_color = blend_color(enemy.color, "#ffb15e", 0.68)
            self.draw_glow_disc(enemy.x, enemy.y, enemy.radius * 0.48, ember_color, layers=1, spread=3)

        if enemy.kind == "swift":
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius + 1, 4, rotation=heading),
                fill=enemy.color,
                outline=outline,
                width=3,
            )
            tail_x = enemy.x - math.cos(heading) * (enemy.radius + 2)
            tail_y = enemy.y - math.sin(heading) * (enemy.radius + 2)
            self.canvas.create_line(enemy.x, enemy.y, tail_x, tail_y, fill=core, width=3, capstyle=tk.ROUND)
        elif enemy.kind == "brute":
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius + 2, 6, rotation=heading + math.pi / 6),
                fill=enemy.color,
                outline=outline,
                width=3,
            )
            self.canvas.create_polygon(
                enemy.x - enemy.radius * 0.7,
                enemy.y - 4,
                enemy.x + enemy.radius * 0.7,
                enemy.y - 4,
                enemy.x + enemy.radius * 0.45,
                enemy.y + enemy.radius * 0.7,
                enemy.x - enemy.radius * 0.45,
                enemy.y + enemy.radius * 0.7,
                fill=core,
                outline="",
            )
        elif enemy.kind == "ghost":
            # Translucent pulsing spirit
            ghost_pulse = 0.5 + 0.5 * math.sin(self.scene_time * 6.0 + enemy.x * 0.05)
            ghost_color = blend_color("#102038", enemy.color, 0.5 + ghost_pulse * 0.3)
            ghost_outline = blend_color("#4070a0", "#ffffff", 0.3 + ghost_pulse * 0.4)
            self.canvas.create_oval(
                enemy.x - enemy.radius, enemy.y - enemy.radius,
                enemy.x + enemy.radius, enemy.y + enemy.radius,
                fill=ghost_color, outline=ghost_outline, width=2,
            )
            for wisp in range(4):
                wisp_angle = self.scene_time * 3.0 + wisp * (math.tau / 4)
                wx = enemy.x + math.cos(wisp_angle) * enemy.radius * 0.7
                wy = enemy.y + math.sin(wisp_angle) * enemy.radius * 0.7
                self.canvas.create_oval(wx - 3, wy - 3, wx + 3, wy + 3, fill=enemy.color, outline="")
        elif enemy.kind == "boss":
            # Giant menacing boss
            boss_pulse = 0.5 + 0.5 * math.sin(self.scene_time * 3.5)
            boss_glow = blend_color(enemy.color, "#ffffff", 0.15 + boss_pulse * 0.2)
            boss_outline = "#ffe0e0" if enemy.hit_flash > 0 else blend_color(enemy.color, "#ff0000", 0.6)
            self.draw_glow_disc(enemy.x, enemy.y, enemy.radius + 4, enemy.color, layers=4, spread=7)
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius + 3, 8, rotation=self.scene_time * 0.6),
                fill=enemy.color, outline=boss_outline, width=3,
            )
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius * 0.65, 8, rotation=self.scene_time * -0.9),
                fill=boss_glow, outline="",
            )
            # Boss "eye"
            for pupil in range(3):
                pa = self.scene_time * 2.5 + pupil * (math.tau / 3)
                px2 = enemy.x + math.cos(pa) * enemy.radius * 0.4
                py2 = enemy.y + math.sin(pa) * enemy.radius * 0.4
                self.canvas.create_oval(px2 - 4, py2 - 4, px2 + 4, py2 + 4, fill="#ffffff", outline="")
                self.canvas.create_oval(px2 - 2, py2 - 2, px2 + 2, py2 + 2, fill="#ff2244", outline="")
            # Boss healthbar (larger)
            bar_w = enemy.radius * 3.5
            hp_ratio = clamp(enemy.hp / enemy.max_hp, 0.0, 1.0)
            bx = enemy.x - bar_w / 2
            by = enemy.y - enemy.radius - 18
            self.canvas.create_rectangle(bx, by, bx + bar_w, by + 8, fill="#0f1824", outline="#ff4455", width=1)
            bar_color = blend_color("#ff4455", "#ff9944", 1.0 - hp_ratio)
            self.canvas.create_rectangle(bx, by, bx + bar_w * hp_ratio, by + 8, fill=bar_color, outline="")
            self.canvas.create_text(enemy.x, by - 10, text="BOSS", fill="#ff3355", font=("Segoe UI", 8, "bold"))
        elif enemy.kind == "warden":
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius + 2, 6, rotation=heading + math.pi / 6),
                fill=enemy.color,
                outline=outline,
                width=3,
            )
            self.draw_soft_ring(enemy.x, enemy.y, enemy.radius + 6, "#a9c7ff", width=2, layers=2, gap=4)
            self.canvas.create_polygon(
                enemy.x,
                enemy.y - enemy.radius * 0.75,
                enemy.x + enemy.radius * 0.55,
                enemy.y,
                enemy.x,
                enemy.y + enemy.radius * 0.75,
                enemy.x - enemy.radius * 0.55,
                enemy.y,
                fill=core,
                outline="",
            )
        elif enemy.kind == "splitter":
            spin = self.scene_time * 3.0
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius + 1, 5, rotation=spin),
                fill=enemy.color,
                outline=outline,
                width=3,
            )
            self.canvas.create_polygon(
                *polygon_points(enemy.x, enemy.y, enemy.radius * 0.48, 5, rotation=-spin * 1.4),
                fill=core,
                outline="",
            )
        else:
            self.canvas.create_oval(
                enemy.x - enemy.radius,
                enemy.y - enemy.radius,
                enemy.x + enemy.radius,
                enemy.y + enemy.radius,
                fill=enemy.color,
                outline=outline,
                width=3,
            )
            self.canvas.create_oval(
                enemy.x - enemy.radius * 0.45,
                enemy.y - enemy.radius * 0.45,
                enemy.x + enemy.radius * 0.45,
                enemy.y + enemy.radius * 0.45,
                fill=core,
                outline="",
            )

        if enemy.kind not in ("boss",):
            eye_x = enemy.x + math.cos(heading) * enemy.radius * 0.28
            eye_y = enemy.y + math.sin(heading) * enemy.radius * 0.28
            eye_color = "#ffb05e" if burn_active else "#7dff8c" if poison_active else "#ffffff"
            self.canvas.create_oval(eye_x - 2.5, eye_y - 2.5, eye_x + 2.5, eye_y + 2.5, fill=eye_color, outline="")

    def draw_overlay_card(
            self,
            x: float,
            y: float,
            width: float,
            height: float,
            accent: str,
            title: str,
            value: str,
            subtitle: str = "",
    ) -> None:
        outline = blend_color("#15283d", accent, 0.55)
        self.canvas.create_rectangle(x, y, x + width, y + height, fill="#0c1622", outline=outline, width=2)
        self.canvas.create_rectangle(x, y, x + width, y + 5, fill=accent, outline="")
        self.canvas.create_text(x + 12, y + 16, text=title, anchor="nw", fill="#8eb5dc", font=("Segoe UI", 9, "bold"))
        self.canvas.create_text(x + 12, y + 34, text=value, anchor="nw", fill="#f6fbff", font=("Segoe UI", 15, "bold"))
        if subtitle:
            self.canvas.create_text(x + 12, y + height - 17, text=subtitle, anchor="nw", fill="#9fc2e8",
                                    font=("Segoe UI", 9))

    def render(self) -> None:
        # Screen shake offset
        sx = sy = 0.0
        if self.screen_shake_time > 0:
            fade = self.screen_shake_time / max(self.screen_shake_duration, 0.001)
            sx = random.uniform(-self.screen_shake_amp, self.screen_shake_amp) * fade
            sy = random.uniform(-self.screen_shake_amp, self.screen_shake_amp) * fade
            self.canvas.scan_mark(0, 0)
            self.canvas.scan_dragto(int(sx), int(sy), gain=1)

        self.canvas.delete("all")
        self.draw_background()
        self.draw_path()
        self.draw_build_pads()
        self.draw_build_preview()
        self.draw_base()
        self.draw_towers()
        self.draw_projectiles()
        self.draw_lightning_chains()
        self.draw_enemies()
        self.draw_shockwaves()
        self.draw_particles()
        self.draw_text_particles()
        self.draw_player()
        self.draw_orbital_strike_indicator()
        self.draw_overlay()

    def draw_background(self) -> None:
        # Simplified background to remove the massive lag
        self.canvas.create_rectangle(0, 0, PLAYFIELD_WIDTH, WINDOW_HEIGHT, fill="#0d1826", outline="")

        for x in range(0, PLAYFIELD_WIDTH, 112):
            self.canvas.create_line(x, 0, x, WINDOW_HEIGHT, fill="#173049")
        for y in range(0, WINDOW_HEIGHT, 112):
            self.canvas.create_line(0, y, PLAYFIELD_WIDTH, y, fill="#173049")

        # Removed expensive backdrop nodes and skyline drawing which generated thousands of rectangles per frame
        self.canvas.create_rectangle(0, WINDOW_HEIGHT - 78, PLAYFIELD_WIDTH, WINDOW_HEIGHT, fill="#08111c", outline="")

    def draw_path(self) -> None:
        flattened = [coordinate for point in PATH_POINTS for coordinate in point]
        lane_pulse = 0.5 + 0.5 * math.sin(self.scene_time * 1.8)
        self.canvas.create_line(*flattened, width=PATH_WIDTH + 22, fill="#0b131c", smooth=True, capstyle=tk.ROUND,
                                joinstyle=tk.ROUND)
        self.canvas.create_line(*flattened, width=PATH_WIDTH + 12, fill="#253b4f", smooth=True, capstyle=tk.ROUND,
                                joinstyle=tk.ROUND)
        self.canvas.create_line(*flattened, width=PATH_WIDTH, fill="#645545", smooth=True, capstyle=tk.ROUND,
                                joinstyle=tk.ROUND)
        self.canvas.create_line(*flattened, width=PATH_WIDTH - 14, fill="#8c755b", smooth=True, capstyle=tk.ROUND,
                                joinstyle=tk.ROUND)
        self.canvas.create_line(*flattened, width=PATH_WIDTH - 32,
                                fill=blend_color("#8f7355", "#c8b07d", lane_pulse * 0.45), smooth=True,
                                capstyle=tk.ROUND, joinstyle=tk.ROUND)
        self.canvas.create_line(
            *flattened,
            width=3,
            fill="#fff4b8",
            smooth=True,
            capstyle=tk.ROUND,
            joinstyle=tk.ROUND,
            dash=(14, 14),
            dashoffset=int(self.scene_time * 140) % 28,
        )
        for index, (point_x, point_y) in enumerate(PATH_POINTS[:-1]):
            pulse = 0.5 + 0.5 * math.sin(self.scene_time * 2.2 + index * 0.4)
            color = blend_color("#1f3246", "#7fd1ff", pulse * 0.35)
            self.canvas.create_oval(point_x - 7, point_y - 7, point_x + 7, point_y + 7, fill=color, outline="")

        spawn_x, spawn_y = PATH_POINTS[0]
        portal_pulse = 0.5 + 0.5 * math.sin(self.scene_time * 3.8)
        self.draw_soft_ring(spawn_x, spawn_y, 22 + portal_pulse * 5, "#76ffd2", width=2, layers=2, gap=6)
        self.canvas.create_oval(spawn_x - 10, spawn_y - 10, spawn_x + 10, spawn_y + 10, fill="#7fffe0", outline="")

    def draw_build_pads(self) -> None:
        affordable_kind = self.selected_tower
        affordable = affordable_kind is not None and self.gold >= TOWER_TYPES[affordable_kind]["cost"]
        cell_size = BUILD_CELL_SIZE * 0.5
        for index, (pad_x, pad_y) in enumerate(BUILD_CELLS):
            occupied = index in self.occupied_pads
            pulse = 0.5 + 0.5 * math.sin(self.scene_time * 3.3 + index * 0.7)
            if occupied:
                fill = "#2a394d"
                outline = "#7f9cbc"
            elif self.selected_tower:
                fill = blend_color("#27415b", "#4f8f6b", 0.45 if affordable else 0.1)
                outline = "#c2ffd9" if affordable else "#ffc1c1"
            else:
                fill = "#223245"
                outline = "#89a8c5"

            if self.selected_cell_index == index:
                self.draw_soft_ring(pad_x, pad_y, BUILD_CELL_SIZE * 0.75, outline, width=2, layers=1, gap=4)

            self.canvas.create_rectangle(
                pad_x - cell_size,
                pad_y - cell_size,
                pad_x + cell_size,
                pad_y + cell_size,
                fill=fill,
                outline=outline,
                width=2,
            )
            self.canvas.create_rectangle(
                pad_x - cell_size + 4,
                pad_y - cell_size + 4,
                pad_x + cell_size - 4,
                pad_y + cell_size - 4,
                fill=blend_color(fill, "#d9f2ff", 0.12),
                outline="",
            )
            if not occupied:
                self.canvas.create_rectangle(
                    pad_x - 3,
                    pad_y - 1,
                    pad_x + 3,
                    pad_y + 1,
                    fill=blend_color("#0f1b2a", outline, 0.85),
                    outline="",
                )
                self.canvas.create_rectangle(
                    pad_x - 1,
                    pad_y - 3,
                    pad_x + 1,
                    pad_y + 3,
                    fill=blend_color("#0f1b2a", outline, 0.85),
                    outline="",
                )
            elif self.selected_cell_index == index:
                self.canvas.create_rectangle(
                    pad_x - cell_size - 3,
                    pad_y - cell_size - 3,
                    pad_x + cell_size + 3,
                    pad_y + cell_size + 3,
                    outline=blend_color("#102033", outline, 0.55 + pulse * 0.15),
                    width=2,
                )

    def draw_build_preview(self) -> None:
        if self.selected_tower is None:
            return
        pad_index = self.find_build_pad(*self.mouse_pos)
        if pad_index is None or pad_index in self.occupied_pads:
            return

        pad_x, pad_y = BUILD_CELLS[pad_index]
        data = TOWER_TYPES[self.selected_tower]
        affordable = self.gold >= data["cost"]
        ring_color = data["accent"] if affordable else "#ff9c9c"
        self.draw_soft_ring(pad_x, pad_y, data["range"], ring_color, width=2, layers=2, gap=8)
        self.draw_tower_sprite(pad_x, pad_y, self.selected_tower, self.scene_time * 1.3, preview=True, level=1)

    def draw_base(self) -> None:
        base_x, base_y = PATH_POINTS[-1]
        pulse = 0.5 + 0.5 * math.sin(self.scene_time * 2.0)
        shield_mix = clamp(self.shield_pulse_flash / 1.35, 0.0, 1.0)
        shield_color = blend_color("#8bd7ff", "#f7fbff", shield_mix * 0.55)
        self.draw_glow_disc(base_x, base_y, 24 + pulse * 8 + shield_mix * 12, shield_color, layers=4, spread=6)
        self.canvas.create_rectangle(base_x - 30, base_y - 30, base_x + 30, base_y + 30, fill="#213854",
                                     outline=shield_color, width=3)
        self.canvas.create_polygon(
            base_x,
            base_y - 18,
            base_x + 18,
            base_y,
            base_x,
            base_y + 18,
            base_x - 18,
            base_y,
            fill=blend_color("#213854", shield_color, 0.55),
            outline="",
        )
        self.draw_soft_ring(base_x, base_y, 36 + pulse * 3 + shield_mix * 8, shield_color, width=2, layers=2, gap=7)
        if shield_mix > 0:
            shield_radius = SHIELD_PULSE_RADIUS * (0.72 + shield_mix * 0.28)
            self.canvas.create_oval(
                base_x - shield_radius,
                base_y - shield_radius,
                base_x + shield_radius,
                base_y + shield_radius,
                outline=blend_color("#102033", shield_color, 0.42),
                width=2,
                dash=(10, 12),
            )
        self.canvas.create_text(base_x, base_y + 48, text=f"BASE {self.base_hp}/{self.base_max_hp}", fill="#f0f6ff",
                                font=("Segoe UI", 11, "bold"))

    def draw_towers(self) -> None:
        for tower in self.towers:
            if tower.cell_index == self.selected_cell_index:
                accent = TOWER_TYPES[tower.kind]["accent"]
                stats = self.get_tower_stats(tower)
                self.draw_soft_ring(tower.x, tower.y, BUILD_CELL_SIZE * 0.9 + tower.level * 2, accent, width=2,
                                    layers=2, gap=5)
                self.draw_soft_ring(tower.x, tower.y, stats["range"], accent, width=1, layers=1, gap=5)
            self.draw_tower_sprite(tower.x, tower.y, tower.kind, tower.barrel_angle, level=tower.level)

    def draw_projectiles(self) -> None:
        for projectile in self.projectiles:
            trail_scale = 0.03 if projectile.source == "player" else 0.042
            trail_x = projectile.x - projectile.vx * trail_scale
            trail_y = projectile.y - projectile.vy * trail_scale
            trail_color = blend_color("#102033", projectile.color, 0.55)
            trail_width = 2 if projectile.source == "player" else 3
            if projectile.source == "sniper":
                trail_width = 4

            if projectile.trail_variant == "venom":
                dir_x, dir_y = normalize(projectile.vx, projectile.vy)
                perp_x, perp_y = -dir_y, dir_x
                for side in (-1, 1):
                    wobble = math.sin(projectile.age * 14 + projectile.phase + side * 0.8) * 4
                    self.canvas.create_line(
                        trail_x + perp_x * wobble,
                        trail_y + perp_y * wobble,
                        projectile.x,
                        projectile.y,
                        fill=blend_color("#102033", projectile.color, 0.72),
                        width=3,
                        capstyle=tk.ROUND,
                    )
                orbit = 3 + math.sin(projectile.age * 12 + projectile.phase) * 2
                self.draw_glow_disc(projectile.x, projectile.y, projectile.radius + 1, projectile.color, layers=3,
                                    spread=2)
                self.canvas.create_oval(
                    projectile.x - projectile.radius - 2,
                    projectile.y - projectile.radius - 2,
                    projectile.x + projectile.radius + 2,
                    projectile.y + projectile.radius + 2,
                    outline=blend_color(projectile.color, "#ffffff", 0.25),
                    width=2,
                )
                self.canvas.create_oval(
                    projectile.x - orbit,
                    projectile.y - orbit,
                    projectile.x + orbit,
                    projectile.y + orbit,
                    fill=blend_color(projectile.color, "#ffffff", 0.35),
                    outline="",
                )
            elif projectile.trail_variant == "rocket":
                dir_x, dir_y = normalize(projectile.vx, projectile.vy)
                rear_x = projectile.x - dir_x * 14
                rear_y = projectile.y - dir_y * 14
                self.canvas.create_line(rear_x, rear_y, projectile.x, projectile.y,
                                        fill=blend_color("#102033", "#ffcf9e", 0.82), width=4, capstyle=tk.ROUND)
                for puff in range(3):
                    puff_x = rear_x - dir_x * (puff * 4)
                    puff_y = rear_y - dir_y * (puff * 4)
                    puff_size = 3 + puff
                    self.canvas.create_oval(
                        puff_x - puff_size,
                        puff_y - puff_size,
                        puff_x + puff_size,
                        puff_y + puff_size,
                        fill=blend_color("#4b5666", "#ffd5ae", 0.3),
                        outline="",
                    )
                nose_x = projectile.x + dir_x * 6
                nose_y = projectile.y + dir_y * 6
                side_x = -dir_y * 3
                side_y = dir_x * 3
                self.canvas.create_polygon(
                    projectile.x + side_x,
                    projectile.y + side_y,
                    nose_x,
                    nose_y,
                    projectile.x - side_x,
                    projectile.y - side_y,
                    rear_x,
                    rear_y,
                    fill=projectile.color,
                    outline="#fff2dd",
                )
            else:
                self.canvas.create_line(trail_x, trail_y, projectile.x, projectile.y, fill=trail_color,
                                        width=trail_width, capstyle=tk.ROUND)
                self.draw_glow_disc(projectile.x, projectile.y, projectile.radius, projectile.color, layers=2, spread=2)
            if projectile.trail_variant != "rocket":
                self.canvas.create_oval(
                    projectile.x - projectile.radius,
                    projectile.y - projectile.radius,
                    projectile.x + projectile.radius,
                    projectile.y + projectile.radius,
                    fill=projectile.color,
                    outline="",
                )

    def draw_enemies(self) -> None:
        for enemy in self.enemies:
            self.draw_enemy_sprite(enemy)
            if enemy.kind == "boss":
                continue  # boss draws its own health bar in draw_enemy_sprite
            bar_width = enemy.radius * 2.2
            hp_ratio = clamp(enemy.hp / enemy.max_hp, 0.0, 1.0)
            left = enemy.x - bar_width / 2
            right = enemy.x + bar_width / 2
            top = enemy.y - enemy.radius - 11
            self.canvas.create_rectangle(left, top, right, top + 5, fill="#0f1824", outline="")
            self.canvas.create_rectangle(left, top, left + bar_width * hp_ratio, top + 5, fill="#7dff8c", outline="")
            if enemy.shield > 0:
                shield_ratio = clamp(enemy.shield / max(enemy.max_hp, 1.0), 0.0, 1.0)
                self.canvas.create_rectangle(left, top - 5, right, top - 2, fill="#112239", outline="")
                self.canvas.create_rectangle(
                    left,
                    top - 5,
                    left + bar_width * shield_ratio,
                    top - 2,
                    fill="#8eb7ff",
                    outline="",
                )

    def draw_shockwaves(self) -> None:
        for wave in self.shockwaves:
            wave_color = blend_color("#102033", wave.color, 0.22 + wave.life * 0.9)
            self.canvas.create_oval(
                wave.x - wave.radius,
                wave.y - wave.radius,
                wave.x + wave.radius,
                wave.y + wave.radius,
                outline=wave_color,
                width=max(1, int(wave.width)),
            )
            self.canvas.create_oval(
                wave.x - wave.radius * 0.72,
                wave.y - wave.radius * 0.72,
                wave.x + wave.radius * 0.72,
                wave.y + wave.radius * 0.72,
                outline=blend_color("#102033", wave.color, 0.12 + wave.life * 0.45),
                width=1,
            )

    def draw_particles(self) -> None:
        for particle in self.particles:
            if particle.size > 2.4:
                self.canvas.create_oval(
                    particle.x - particle.size * 1.9,
                    particle.y - particle.size * 1.9,
                    particle.x + particle.size * 1.9,
                    particle.y + particle.size * 1.9,
                    outline=blend_color("#102033", particle.color, 0.35),
                    width=1,
                )
            self.canvas.create_oval(
                particle.x - particle.size,
                particle.y - particle.size,
                particle.x + particle.size,
                particle.y + particle.size,
                fill=particle.color,
                outline="",
            )

    def draw_lightning_chains(self) -> None:
        for chain in self.lightning_chains:
            alpha = chain.life / max(chain.max_life, 0.001)
            chain_color = blend_color("#102033", chain.color, alpha)
            glow_color = blend_color("#102033", chain.color, alpha * 0.45)
            for i in range(len(chain.points) - 1):
                x1, y1 = chain.points[i]
                x2, y2 = chain.points[i + 1]
                # zigzag jitter effect
                mid_x = (x1 + x2) / 2 + random.uniform(-6, 6)
                mid_y = (y1 + y2) / 2 + random.uniform(-6, 6)
                self.canvas.create_line(x1, y1, mid_x, mid_y, x2, y2, fill=glow_color, width=5, smooth=True,
                                        capstyle=tk.ROUND)
                self.canvas.create_line(x1, y1, mid_x, mid_y, x2, y2, fill=chain_color, width=2, smooth=True,
                                        capstyle=tk.ROUND)
                self.canvas.create_oval(x2 - 4, y2 - 4, x2 + 4, y2 + 4, fill=chain_color, outline="")

    def draw_text_particles(self) -> None:
        for tp in self.text_particles:
            alpha = tp.life / max(tp.max_life, 0.001)
            color = blend_color("#102033", tp.color, max(0.1, alpha))
            size = 9 if len(tp.text) <= 3 else 8
            self.canvas.create_text(
                tp.x + 1, tp.y + 1,
                text=tp.text, fill="#08111c",
                font=("Segoe UI", size, "bold"),
            )
            self.canvas.create_text(
                tp.x, tp.y,
                text=tp.text, fill=color,
                font=("Segoe UI", size, "bold"),
            )

    def draw_orbital_strike_indicator(self) -> None:
        if self.orbital_strike_active:
            sx, sy = self.orbital_strike_pos
            progress = 1.0 - (self.orbital_strike_timer / 1.8)
            pulse = 0.5 + 0.5 * math.sin(self.scene_time * 18.0)
            radius = 90
            # targeting reticle
            self.canvas.create_oval(
                sx - radius, sy - radius, sx + radius, sy + radius,
                outline=blend_color("#ff4400", "#ffdd00", pulse), width=2, dash=(8, 4)
            )
            self.canvas.create_oval(
                sx - 14, sy - 14, sx + 14, sy + 14,
                outline="#ff2200", width=3,
            )
            self.canvas.create_line(sx - 22, sy, sx + 22, sy, fill="#ff4400", width=2)
            self.canvas.create_line(sx, sy - 22, sx, sy + 22, fill="#ff4400", width=2)
            bar_w = 120
            bar_h = 8
            bar_x = sx - bar_w / 2
            bar_y = sy - radius - 22
            self.canvas.create_rectangle(bar_x, bar_y, bar_x + bar_w, bar_y + bar_h, fill="#0c1622", outline="#ff4400",
                                         width=1)
            self.canvas.create_rectangle(bar_x, bar_y, bar_x + bar_w * progress, bar_y + bar_h, fill="#ff4400",
                                         outline="")
            self.canvas.create_text(sx, bar_y - 12, text="ORBITAL LOCK", fill="#ff6622", font=("Segoe UI", 8, "bold"))
        elif self.orbital_strike_cooldown > 0:
            # Draw cooldown indicator near crosshair unobtrusively
            cd_pct = self.orbital_strike_cooldown / 30.0
            cx, cy = self.mouse_pos
            bar_w = 60
            self.canvas.create_rectangle(cx - bar_w / 2, cy + 18, cx + bar_w / 2, cy + 24, fill="#0c1622",
                                         outline="#ff6622", width=1)
            self.canvas.create_rectangle(cx - bar_w / 2, cy + 18, cx - bar_w / 2 + bar_w * (1.0 - cd_pct), cy + 24,
                                         fill="#ff6622", outline="")
            self.canvas.create_text(cx, cy + 32, text=f"E: {self.orbital_strike_cooldown:.0f}s", fill="#ff8844",
                                    font=("Segoe UI", 7))

    def draw_player(self) -> None:
        weapon = PLAYER_WEAPONS[self.current_weapon]
        glow_color = weapon["accent"] if self.current_weapon == "venom" else "#5eb2ff"
        body_color = blend_color("#56a6ec", weapon["accent"], 0.3 if self.current_weapon == "venom" else 0.0)
        move_amount = 1.0 if any(
            key in self.keys_held for key in ("w", "a", "s", "d", "up", "down", "left", "right")) else 0.0
        pulse = 0.5 + 0.5 * math.sin(self.scene_time * 5.0)
        self.canvas.create_oval(
            self.player_x - 20,
            self.player_y - 6,
            self.player_x + 20,
            self.player_y + 24,
            fill="#08111c",
            outline="",
        )
        self.draw_glow_disc(self.player_x, self.player_y, 14 + pulse * 4, glow_color, layers=3, spread=4)
        self.draw_soft_ring(self.player_x, self.player_y, 18 + move_amount * 2, glow_color, width=2, layers=1)
        self.canvas.create_oval(
            self.player_x - self.player_radius,
            self.player_y - self.player_radius,
            self.player_x + self.player_radius,
            self.player_y + self.player_radius,
            fill=body_color,
            outline="#e8f3ff",
            width=3,
        )
        self.canvas.create_oval(
            self.player_x - 6,
            self.player_y - 6,
            self.player_x + 6,
            self.player_y + 6,
            fill="#ebf7ff",
            outline="",
        )
        shoulder_x = math.cos(self.player_facing + math.pi / 2) * 8
        shoulder_y = math.sin(self.player_facing + math.pi / 2) * 8
        self.canvas.create_line(
            self.player_x - shoulder_x,
            self.player_y - shoulder_y,
            self.player_x + shoulder_x,
            self.player_y + shoulder_y,
            fill="#d2ebff",
            width=4,
            capstyle=tk.ROUND,
        )
        gun_x = self.player_x + math.cos(self.player_facing) * 24
        gun_y = self.player_y + math.sin(self.player_facing) * 24
        muzzle_x = self.player_x + math.cos(self.player_facing) * 30
        muzzle_y = self.player_y + math.sin(self.player_facing) * 30
        self.canvas.create_line(self.player_x, self.player_y, gun_x, gun_y, fill="#ffffff", width=6, capstyle=tk.ROUND)
        self.canvas.create_line(gun_x, gun_y, muzzle_x, muzzle_y, fill=blend_color("#b9ebff", weapon["accent"], 0.45),
                                width=4, capstyle=tk.ROUND)
        self.canvas.create_oval(muzzle_x - 3, muzzle_y - 3, muzzle_x + 3, muzzle_y + 3, fill="#f7fbff", outline="")
        if self.current_weapon == "venom":
            for orb in range(3):
                orbit_angle = self.scene_time * 4.8 + orb * (math.tau / 3)
                orb_x = self.player_x + math.cos(orbit_angle) * 19
                orb_y = self.player_y + math.sin(orbit_angle) * 19
                self.canvas.create_oval(orb_x - 3, orb_y - 3, orb_x + 3, orb_y + 3, fill=weapon["accent"], outline="")
        if self.weapon_swap_timer > 0:
            for shard in range(5):
                shard_angle = self.scene_time * 7.0 + shard * (math.tau / 5)
                inner_x = self.player_x + math.cos(shard_angle) * 24
                inner_y = self.player_y + math.sin(shard_angle) * 24
                outer_x = self.player_x + math.cos(shard_angle) * (35 + self.weapon_swap_timer * 10)
                outer_y = self.player_y + math.sin(shard_angle) * (35 + self.weapon_swap_timer * 10)
                self.canvas.create_line(inner_x, inner_y, outer_x, outer_y, fill=weapon["accent"], width=3,
                                        capstyle=tk.ROUND)
        cross_x, cross_y = self.mouse_pos
        cross_pulse = 8 + pulse * 3
        self.canvas.create_oval(cross_x - cross_pulse, cross_y - cross_pulse, cross_x + cross_pulse,
                                cross_y + cross_pulse, outline=weapon["accent"], width=2)
        self.canvas.create_line(cross_x - 12, cross_y, cross_x - 3, cross_y, fill=weapon["accent"], width=2)
        self.canvas.create_line(cross_x + 3, cross_y, cross_x + 12, cross_y, fill=weapon["accent"], width=2)
        self.canvas.create_line(cross_x, cross_y - 12, cross_x, cross_y - 3, fill=weapon["accent"], width=2)
        self.canvas.create_line(cross_x, cross_y + 3, cross_x, cross_y + 12, fill=weapon["accent"], width=2)

    def draw_overlay(self) -> None:
        self.draw_overlay_card(18, 16, 120, 68, "#5eb2ff", "WAVE", f"{self.wave}", f"{len(self.enemies)} active")
        self.draw_overlay_card(150, 16, 120, 68, "#7dff8c", "BASE", f"{self.base_hp}", "integrity")
        self.draw_overlay_card(282, 16, 150, 68, "#ffd77d", "RESOURCES", f"${self.gold}", f"score {self.score}")
        weapon = PLAYER_WEAPONS[self.current_weapon]
        self.draw_overlay_card(444, 16, 210, 68, weapon["accent"], "WEAPON", f"{weapon['slot']} {weapon['label']}",
                               weapon["role"])
        self.draw_overlay_card(666, 16, 170, 68, "#c7b0ff", "BEST RUN", f"{self.best_score}",
                               f"best wave {self.best_wave}")
        shield_value = "Q READY" if self.shield_pulse_cooldown <= 0 else f"Q {self.shield_pulse_cooldown:0.0f}s"
        self.draw_overlay_card(848, 16, 134, 68, "#aee6ff", "SHIELD", shield_value, "repair + slow")
        if self.selected_tower:
            data = TOWER_TYPES[self.selected_tower]
            self.draw_overlay_card(18, 98, 250, 62, data["accent"], "BUILD MODE", data["label"], data["role"])
        elif self.selected_cell_index is not None:
            tower = self.get_tower_by_cell(self.selected_cell_index)
            if tower is not None:
                stats = self.get_tower_stats(tower)
                subtitle = (
                    f"range {int(stats['range'])} | damage {stats['damage']} | "
                    f"target {TARGET_MODE_LABELS[tower.target_mode]}"
                )
                self.draw_overlay_card(18, 98, 280, 62, TOWER_TYPES[tower.kind]["accent"],
                                       f"{stats['label']} L{tower.level}", "upgrade / merge ready", subtitle)
        if self.weapon_swap_timer > 0:
            banner_width = 290
            banner_left = PLAYFIELD_WIDTH / 2 - banner_width / 2
            self.canvas.create_rectangle(banner_left, 92, banner_left + banner_width, 132, fill="#0c1622",
                                         outline=weapon["accent"], width=3)
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                112,
                text=f"{weapon['label']} ENGAGED",
                fill="#f6fbff",
                font=("Segoe UI", 14, "bold"),
            )
        if self.wave_banner_timer > 0:
            banner_width = 430
            banner_left = PLAYFIELD_WIDTH / 2 - banner_width / 2
            accent = blend_color("#0c1622", "#76ffd2", 0.55)
            self.canvas.create_rectangle(banner_left, 150, banner_left + banner_width, 198, fill="#09111b",
                                         outline=accent, width=3)
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                174,
                text=self.wave_banner_text,
                fill="#ecfffa",
                font=("Segoe UI", 16, "bold"),
            )
        if self.paused and not self.game_over:
            self.canvas.create_rectangle(250, 250, PLAYFIELD_WIDTH - 250, 420, fill="#08111c", outline="#8bd7ff",
                                         width=4)
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                304,
                text="PAUSED",
                fill="#eef7ff",
                font=("Segoe UI", 26, "bold"),
            )
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                350,
                text="Press P or use the Pause button to resume",
                fill="#9fc2e8",
                font=("Segoe UI", 13),
            )
        if self.game_over:
            self.canvas.create_rectangle(180, 240, PLAYFIELD_WIDTH - 180, 470, fill="#08111c", outline="#ff9d9d",
                                         width=4)
            self.canvas.create_rectangle(180, 240, PLAYFIELD_WIDTH - 180, 248, fill="#ff9d9d", outline="")
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                300,
                text="GAME OVER",
                fill="#fff0f0",
                font=("Segoe UI", 28, "bold"),
            )
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                350,
                text=f"You reached wave {self.wave} with score {self.score}",
                fill="#e4ecff",
                font=("Segoe UI", 15),
            )
            self.canvas.create_text(
                PLAYFIELD_WIDTH / 2,
                394,
                text="Press R or use Restart to try again",
                fill="#ffd9a4",
                font=("Segoe UI", 13, "bold"),
            )


def main() -> None:
    root = tk.Tk()
    TowerDefenseGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()
