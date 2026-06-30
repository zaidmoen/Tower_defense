"""Global constants and configuration for Sentinel Route Reborn."""
from __future__ import annotations

WIDTH = 1360
HEIGHT = 760
FPS = 60
UI_W = 330
FIELD_W = WIDTH - UI_W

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
PATH_WIDTH = 56
PAD_SIZE = 31
SAVE_PATH = "data/save.json"
VICTORY_WAVE = 20
MAX_BASE_HP = 22

DIFFICULTIES = {
    "easy":      {"label": "Easy",      "hp": 0.82, "speed": 0.92, "gold": 1.15, "score": 0.9,  "cores": 0.85},
    "normal":    {"label": "Normal",    "hp": 1.0,  "speed": 1.0,  "gold": 1.0,  "score": 1.0,  "cores": 1.0},
    "hard":      {"label": "Hard",      "hp": 1.28, "speed": 1.12, "gold": 0.9,  "score": 1.35, "cores": 1.35},
    "nightmare": {"label": "Nightmare", "hp": 1.62, "speed": 1.2,  "gold": 0.82, "score": 1.75, "cores": 1.8},
}

COLORS = {
    "bg":     (7,   13,  22),
    "bg2":    (12,  24,  38),
    "panel":  (13,  22,  35),
    "panel2": (18,  34,  52),
    "text":   (235, 245, 255),
    "muted":  (145, 172, 203),
    "gold":   (255, 211, 115),
    "green":  (118, 255, 210),
    "red":    (255, 95,  115),
    "blue":   (102, 185, 255),
    "purple": (201, 158, 255),
    "orange": (255, 141, 88),
}

TOWERS = {
    "blaster": {
        "slot": "1", "name": "Blaster", "role": "rapid fire",
        "cost": 60,  "range": 168, "cooldown": 0.42, "damage": 13,
        "color": (255, 141, 70), "accent": (255, 215, 160),
    },
    "sniper": {
        "slot": "2", "name": "Rail Tower", "role": "long range",
        "cost": 95,  "range": 292, "cooldown": 1.15, "damage": 36,
        "color": (84, 177, 255), "accent": (205, 238, 255),
    },
    "cryo": {
        "slot": "3", "name": "Cryo Coil", "role": "slow control",
        "cost": 80,  "range": 162, "cooldown": 0.78, "damage": 8,
        "slow": 0.55, "slow_time": 1.6,
        "color": (54, 220, 205), "accent": (185, 255, 247),
    },
    "rocket": {
        "slot": "4", "name": "Rocket Pad", "role": "splash damage",
        "cost": 130, "range": 238, "cooldown": 1.35, "damage": 28,
        "splash": 58,
        "color": (201, 77, 48), "accent": (255, 192, 142),
    },
    "tesla": {
        "slot": "5", "name": "Tesla Coil", "role": "chain lightning",
        "cost": 110, "range": 184, "cooldown": 0.95, "damage": 19,
        "chain": 3,
        "color": (138, 94, 190), "accent": (225, 195, 255),
    },
    "laser": {
        "slot": "6", "name": "Laser Beam", "role": "beam melt",
        "cost": 150, "range": 220, "cooldown": 0.08, "damage": 4.7,
        "color": (185, 30, 82), "accent": (255, 120, 165),
    },
    "drone": {
        "slot": "7", "name": "Drone Hive", "role": "smart pursuit",
        "cost": 175, "range": 255, "cooldown": 1.05, "damage": 18,
        "chain": 2,
        "color": (78, 235, 145), "accent": (190, 255, 215),
    },
    "scanner": {
        "slot": "8", "name": "Scanner", "role": "camo reveal",
        "cost": 90,  "range": 240, "cooldown": 2.0, "damage": 0,
        "color": (255, 220, 80), "accent": (255, 240, 160),
    },
    # NEW TOWERS
    "mortar": {
        "slot": "9", "name": "Mortar", "role": "long-range splash",
        "cost": 160, "range": 300, "cooldown": 1.8, "damage": 45,
        "splash": 70,
        "color": (200, 100, 50), "accent": (255, 180, 100),
        "anti_air": True,
    },
    "support": {
        "slot": "0", "name": "Support Drone", "role": "boosts nearby towers",
        "cost": 140, "range": 180, "cooldown": 2.0, "damage": 0,
        "color": (80, 200, 255), "accent": (200, 240, 255),
        "support": True,
    },
}

WEAPONS = {
    "rifle":   {"name": "Pulse Rifle", "cooldown": 0.145, "damage": 14,  "speed": 820,  "color": (255, 238, 170)},
    "venom":   {"name": "Venom",       "cooldown": 0.24,  "damage": 7,   "speed": 650,  "color": (139, 255, 96), "poison": 10},
    "shotgun": {"name": "Shotgun",     "cooldown": 0.55,  "damage": 12,  "speed": 610,  "color": (255, 140, 230), "pellets": 6},
    "railgun": {"name": "Railgun",     "cooldown": 0.78,  "damage": 54,  "speed": 1080, "color": (125, 220, 255), "pierce": 2},
}

TOWER_PATHS: dict[str, dict] = {
    "blaster": {
        "A": {
            "name": "Full-Auto",
            "desc": "+30% fire rate, -15% damage",
            "levels": {
                1: {"damage_mult": 0.88, "cd_mult": 0.72},
                2: {"damage_mult": 0.80, "cd_mult": 0.60},
            },
        },
        "B": {
            "name": "Charged Shot",
            "desc": "Shots pierce 3 enemies, -30% fire rate",
            "levels": {
                1: {"damage_mult": 1.20, "cd_mult": 1.30, "pierce": 3},
                2: {"damage_mult": 1.45, "cd_mult": 1.45, "pierce": 5},
            },
        },
    },
    "sniper": {
        "A": {
            "name": "Marksman",
            "desc": "+40% damage, longer reload",
            "levels": {
                1: {"damage_mult": 1.40, "cd_mult": 1.25},
                2: {"damage_mult": 1.85, "cd_mult": 1.40},
            },
        },
        "B": {
            "name": "Rapid Rail",
            "desc": "+35% fire rate, -20% damage",
            "levels": {
                1: {"damage_mult": 0.82, "cd_mult": 0.68},
                2: {"damage_mult": 0.75, "cd_mult": 0.55},
            },
        },
    },
    "cryo": {
        "A": {
            "name": "Deep Freeze",
            "desc": "Slows enemies to 30% speed",
            "levels": {
                1: {"damage_mult": 1.0, "cd_mult": 1.0},
                2: {"damage_mult": 1.0, "cd_mult": 0.9},
            },
        },
        "B": {
            "name": "Cryo Burst",
            "desc": "+80% damage, larger slow radius",
            "levels": {
                1: {"damage_mult": 1.80, "cd_mult": 1.30, "splash": 30},
                2: {"damage_mult": 2.20, "cd_mult": 1.45, "splash": 55},
            },
        },
    },
    "rocket": {
        "A": {
            "name": "Cluster Bomb",
            "desc": "+60% splash radius",
            "levels": {
                1: {"damage_mult": 0.90, "cd_mult": 1.0, "splash": 40},
                2: {"damage_mult": 0.85, "cd_mult": 1.0, "splash": 80},
            },
        },
        "B": {
            "name": "Hyper Warhead",
            "desc": "+55% damage, -20% splash",
            "levels": {
                1: {"damage_mult": 1.55, "cd_mult": 1.20},
                2: {"damage_mult": 2.00, "cd_mult": 1.40},
            },
        },
    },
    "tesla": {
        "A": {
            "name": "Storm Arc",
            "desc": "+3 chain targets",
            "levels": {
                1: {"damage_mult": 0.90, "cd_mult": 1.0, "chain": 3},
                2: {"damage_mult": 0.85, "cd_mult": 1.0, "chain": 5},
            },
        },
        "B": {
            "name": "Overcharge",
            "desc": "+80% damage per bolt, fewer chains",
            "levels": {
                1: {"damage_mult": 1.80, "cd_mult": 1.0},
                2: {"damage_mult": 2.40, "cd_mult": 0.90},
            },
        },
    },
    "laser": {
        "A": {
            "name": "Heat Ray",
            "desc": "+50% DPS, burns through armor",
            "levels": {
                1: {"damage_mult": 1.50, "cd_mult": 1.0},
                2: {"damage_mult": 2.00, "cd_mult": 0.95},
            },
        },
        "B": {
            "name": "Wide Beam",
            "desc": "+40% range, -20% DPS",
            "levels": {
                1: {"damage_mult": 0.82, "cd_mult": 1.0},
                2: {"damage_mult": 0.78, "cd_mult": 1.0},
            },
        },
    },
    "drone": {
        "A": {
            "name": "Swarm Net",
            "desc": "+4 arc jumps",
            "levels": {
                1: {"damage_mult": 0.85, "cd_mult": 1.0, "chain": 4},
                2: {"damage_mult": 0.80, "cd_mult": 1.0, "chain": 6},
            },
        },
        "B": {
            "name": "Strike Drone",
            "desc": "+90% damage, fewer targets",
            "levels": {
                1: {"damage_mult": 1.90, "cd_mult": 1.15},
                2: {"damage_mult": 2.50, "cd_mult": 1.30},
            },
        },
    },
    "scanner": {
        "A": {
            "name": "Long Range",
            "desc": "+40% reveal range",
            "levels": {
                1: {"damage_mult": 1.0, "cd_mult": 0.9},
                2: {"damage_mult": 1.0, "cd_mult": 0.75},
            },
        },
        "B": {
            "name": "Signal Jammer",
            "desc": "Slows detected enemies 20%",
            "levels": {
                1: {"damage_mult": 1.0, "cd_mult": 1.0},
                2: {"damage_mult": 1.0, "cd_mult": 0.85},
            },
        },
    },
    # NEW paths for new towers
    "mortar": {
        "A": {
            "name": "Heavy Shell",
            "desc": "+70% damage, slower fire rate",
            "levels": {
                1: {"damage_mult": 1.70, "cd_mult": 1.40},
                2: {"damage_mult": 2.20, "cd_mult": 1.60},
            },
        },
        "B": {
            "name": "Rapid Fire",
            "desc": "+40% fire rate, -20% damage",
            "levels": {
                1: {"damage_mult": 0.82, "cd_mult": 0.68},
                2: {"damage_mult": 0.75, "cd_mult": 0.55},
            },
        },
    },
    "support": {
        "A": {
            "name": "Empower",
            "desc": "Boosts damage of nearby towers by 25%",
            "levels": {
                1: {"damage_mult": 1.25, "cd_mult": 1.0},
                2: {"damage_mult": 1.50, "cd_mult": 1.0},
            },
        },
        "B": {
            "name": "Haste",
            "desc": "Reduces cooldown of nearby towers by 20%",
            "levels": {
                1: {"damage_mult": 1.0, "cd_mult": 0.80},
                2: {"damage_mult": 1.0, "cd_mult": 0.70},
            },
        },
    },
}