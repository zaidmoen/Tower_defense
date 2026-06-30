"""Roguelite upgrade card definitions and selection logic for Sentinel Route Reborn."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class Card:
    title: str
    body: str
    rarity: str
    color: tuple[int, int, int]
    key: str
    weight: int = 10


RARITY_COLORS = {
    "COMMON":    (145, 172, 203),
    "RARE":      (102, 185, 255),
    "EPIC":      (201, 158, 255),
    "LEGENDARY": (255, 120, 165),
    "CURSED":    (255, 211, 115),
}


CARD_POOL: list[Card] = [
    # ---- Original cards ----
    Card("Turret Overclock",    "All towers fire 12% faster.",                           "RARE",      RARITY_COLORS["RARE"],      "tower_speed",      12),
    Card("Focused Capacitors",  "All towers deal 18% more damage.",                      "RARE",      RARITY_COLORS["RARE"],      "tower_damage",     12),
    Card("Operator Overdrive",  "Player fire rate +15% and damage +8%.",                 "RARE",      RARITY_COLORS["RARE"],      "operator",         12),
    Card("Cryo Shatter",        "Cryo slow is stronger and lasts longer.",               "EPIC",      RARITY_COLORS["EPIC"],      "cryo",              8),
    Card("Tesla Storm",         "Tesla chains to one extra target.",                     "EPIC",      RARITY_COLORS["EPIC"],      "tesla",             8),
    Card("Rocket Napalm",       "Rocket splash radius increases.",                       "EPIC",      RARITY_COLORS["EPIC"],      "rocket",            8),
    Card("Venom Corrosion",     "Poison damage is 35% stronger.",                        "RARE",      RARITY_COLORS["RARE"],      "poison",           10),
    Card("Greedy Contract",     "+35% gold, but enemies move 6% faster.",                "CURSED",    RARITY_COLORS["CURSED"],    "greed",             6),
    Card("APEX Protocol",       "Strong boost to towers, player, and speed.",            "LEGENDARY", RARITY_COLORS["LEGENDARY"], "apex",              3),
    Card("Orbital Uplink",      "Orbital strike cooldown -30%.",                         "EPIC",      RARITY_COLORS["EPIC"],      "orbital",           7),
    Card("Base Reinforcement",  "Restore 4 base HP (max 18).",                           "RARE",      RARITY_COLORS["RARE"],      "base_heal",         9),
    Card("Salvage Bonus",       "Gain $80 immediately.",                                 "COMMON",    RARITY_COLORS["COMMON"],    "salvage",          14),
    Card("Kinetic Rounds",      "Player bullets pierce 1 extra enemy.",                  "EPIC",      RARITY_COLORS["EPIC"],      "pierce",            7),
    Card("Tower Fund",          "Next tower build is 25% cheaper.",                      "COMMON",    RARITY_COLORS["COMMON"],    "build_discount",   11),
    Card("Berserker Link",      "+20% tower damage, -1 base HP.",                        "CURSED",    RARITY_COLORS["CURSED"],    "berserk",           5),
    Card("Frost Protocol",      "Cryo + Rail synergy damage +15% more.",                 "LEGENDARY", RARITY_COLORS["LEGENDARY"], "frost_synergy",     4),
    Card("Chain Reactor",       "Tesla + Laser kill chains trigger more often.",         "LEGENDARY", RARITY_COLORS["LEGENDARY"], "chain_synergy",     4),
    Card("Emergency Shield",    "Base takes 50% less leak damage this wave.",            "RARE",      RARITY_COLORS["RARE"],      "leak_guard",        8),
    Card("Double Tap",          "Blaster towers fire an extra projectile.",              "EPIC",      RARITY_COLORS["EPIC"],      "blaster_double",    6),
    Card("Gold Rush",           "Double gold from kills for 1 wave.",                    "RARE",      RARITY_COLORS["RARE"],      "gold_rush",         7),
    Card("Last Stand",          "Below 5 base HP: +25% all damage.",                    "LEGENDARY", RARITY_COLORS["LEGENDARY"], "last_stand",        3),
    Card("Swarm Killer",        "+40% damage vs swarm enemies.",                         "RARE",      RARITY_COLORS["RARE"],      "swarm_bane",        9),
    Card("Void Gamble",         "+50% tower damage, -2 base HP.",                        "CURSED",    RARITY_COLORS["CURSED"],    "void_gamble",       4),
    Card("Combat Boots",        "+10% move speed and shorter dash cooldown.",            "RARE",      RARITY_COLORS["RARE"],      "combat_boots",     10),
    Card("Phase Dash",          "Dash distance increases and cooldown drops.",           "EPIC",      RARITY_COLORS["EPIC"],      "phase_dash",        7),
    Card("Marked Targets",      "Player and towers deal more damage to bosses.",         "LEGENDARY", RARITY_COLORS["LEGENDARY"], "boss_mark",         3),
    Card("Neon Arsenal",        "Towers and operator both gain +12% damage.",            "LEGENDARY", RARITY_COLORS["LEGENDARY"], "neon_arsenal",      3),
    Card("Psycho Reactor",      "+32% tower damage and faster shots, but enemies faster.","CURSED",   RARITY_COLORS["CURSED"],    "psycho_reactor",    3),
    Card("Boss Melter",         "Boss damage increases by 35%.",                         "LEGENDARY", RARITY_COLORS["LEGENDARY"], "boss_melter",       3),
    Card("Drone Fabricator",    "Drone Hives gain extra arc jumps and damage.",          "EPIC",      RARITY_COLORS["EPIC"],      "drone_fabricator",  6),
    Card("Rail Accelerator",    "Railgun hits harder, pierces more, and cycles faster.", "EPIC",      RARITY_COLORS["EPIC"],      "rail_accelerator",  6),
    Card("Phase Detector",      "Phase enemies take 45% more damage.",                   "RARE",      RARITY_COLORS["RARE"],      "phase_detector",    8),
    Card("Resource Extractor",  "+1 gold every 3 seconds passively throughout the run.", "EPIC",      RARITY_COLORS["EPIC"],      "resource_extractor", 7),
    Card("Bounty Contract",     "Enemies drop 20% more gold, but start with 30% more HP.","CURSED",    RARITY_COLORS["CURSED"],    "bounty_contract",  6),
    Card("Camo Detector",       "Player and towers can target and reveal Camo enemies.","RARE",      RARITY_COLORS["RARE"],      "camo_detect",      9),
    Card("AP Rounds",           "Player bullets bypass 60% of enemy armor reduction.",   "RARE",      RARITY_COLORS["RARE"],      "ap_rounds",        9),
    Card("Adaptive Ammo",       "Towers deal +30% damage to Armored enemies.",           "EPIC",      RARITY_COLORS["EPIC"],      "adaptive_ammo",    7),
    Card("EMP Surge",           "Disables Energy Drain property.",                       "RARE",      RARITY_COLORS["RARE"],      "emp_surge",        8),
    # ---- NEW cards ----
    Card("Air Superiority",     "Towers deal +40% damage to flying enemies.",           "RARE",      RARITY_COLORS["RARE"],      "air_superiority",  9),
    Card("Berserker Rage",      "Enemies at low health take +50% damage.",              "EPIC",      RARITY_COLORS["EPIC"],      "berserker_rage",   7),
    Card("Shield Breaker",      "Attacks deal 2x damage to shields.",                   "RARE",      RARITY_COLORS["RARE"],      "shield_breaker",   8),
    Card("Support Network",     "Support drones also boost range by 15%.",              "EPIC",      RARITY_COLORS["EPIC"],      "support_network",  6),
    Card("Mortar Barrage",      "Mortar towers fire an extra projectile.",              "LEGENDARY", RARITY_COLORS["LEGENDARY"], "mortar_barrage",   4),
    Card("Weather Control",     "Weather effects are always beneficial.",               "LEGENDARY", RARITY_COLORS["LEGENDARY"], "weather_control",  3),
    Card("Golden Touch",        "All enemies drop double gold for 2 waves.",            "RARE",      RARITY_COLORS["RARE"],      "golden_touch",     7),
    Card("Holographic Decoy",   "Spawns a decoy that attracts enemies for 5s.",         "EPIC",      RARITY_COLORS["EPIC"],      "holo_decoy",       6),
    Card("Reflective Shield",   "Base reflects 20% of damage back to enemies.",         "LEGENDARY", RARITY_COLORS["LEGENDARY"], "reflective_shield",4),
    Card("Elite Hunter",        "Killing an elite enemy gives +50 gold.",               "RARE",      RARITY_COLORS["RARE"],      "elite_hunter",     8),
    Card("Air Strike",          "Orbital strike also damages all flying enemies.",      "EPIC",      RARITY_COLORS["EPIC"],      "air_strike",       5),
    Card("Tower Link",          "Adjacent towers share 10% of their damage.",           "RARE",      RARITY_COLORS["RARE"],      "tower_link",       8),
    Card("Adrenaline",          "Player speed increases as base HP decreases.",         "COMMON",    RARITY_COLORS["COMMON"],    "adrenaline",       12),
    Card("Magnetic Field",      "Enemies near the base are slowed by 30%.",             "EPIC",      RARITY_COLORS["EPIC"],      "magnetic_field",   6),
    Card("Gemini Protocol",     "Every tower spawns a smaller copy that does 40% damage.","LEGENDARY", RARITY_COLORS["LEGENDARY"], "gemini",          3),
]


def roll_cards(count: int = 3, owned_keys: set[str] | None = None) -> list[Card]:
    owned = owned_keys or set()
    pool = [c for c in CARD_POOL if c.key not in owned or c.rarity != "LEGENDARY"]
    if len(pool) < count:
        pool = list(CARD_POOL)
    weights = [c.weight for c in pool]
    picks: list[Card] = []
    available = list(pool)
    avail_weights = list(weights)
    for _ in range(count):
        if not available:
            break
        choice = random.choices(available, weights=avail_weights, k=1)[0]
        picks.append(choice)
        idx = available.index(choice)
        available.pop(idx)
        avail_weights.pop(idx)
    return picks


def apply_card(key: str, perks: dict[str, float], game: object) -> None:
    if key == "tower_speed":
        perks["tower_cooldown"] *= 0.88
    elif key == "tower_damage":
        perks["tower_damage"] *= 1.18
    elif key == "operator":
        perks["player_cooldown"] *= 0.85
        perks["player_damage"] *= 1.08
    elif key == "cryo":
        perks["cryo_power"] += 0.06
        perks["cryo_time"] += 0.35
    elif key == "tesla":
        perks["tesla_chain"] += 1
    elif key == "rocket":
        perks["rocket_splash"] += 16
    elif key == "poison":
        perks["poison_power"] *= 1.35
    elif key == "greed":
        perks["gold_bonus"] *= 1.35
        perks["enemy_speed"] *= 1.06
    elif key == "apex":
        perks["tower_damage"] *= 1.15
        perks["player_damage"] *= 1.15
        perks["tower_cooldown"] *= 0.93
        perks["player_speed"] *= 1.08
    elif key == "orbital":
        perks["orbital_cd"] *= 0.70
    elif key == "base_heal":
        game.base_hp = min(getattr(game, "max_base_hp", 18), game.base_hp + 4)
    elif key == "salvage":
        game.gold += 80
    elif key == "pierce":
        perks["player_pierce"] = perks.get("player_pierce", 0) + 1
    elif key == "build_discount":
        perks["build_discount"] = perks.get("build_discount", 0) + 0.25
    elif key == "berserk":
        perks["tower_damage"] *= 1.20
        game.base_hp = max(1, game.base_hp - 1)
    elif key == "frost_synergy":
        perks["synergy_cryo_sniper"] = perks.get("synergy_cryo_sniper", 1.0) * 1.15
    elif key == "chain_synergy":
        perks["synergy_tesla_laser"] = perks.get("synergy_tesla_laser", 1.0) * 1.25
    elif key == "leak_guard":
        perks["leak_guard"] = 0.5
    elif key == "blaster_double":
        perks["blaster_double"] = 1
    elif key == "gold_rush":
        perks["gold_rush_waves"] = perks.get("gold_rush_waves", 0) + 1
    elif key == "last_stand":
        perks["last_stand"] = 1
    elif key == "swarm_bane":
        perks["swarm_bane"] = perks.get("swarm_bane", 1.0) * 1.4
    elif key == "void_gamble":
        perks["tower_damage"] *= 1.50
        game.base_hp = max(1, game.base_hp - 2)
    elif key == "neon_arsenal":
        perks["tower_damage"] *= 1.12
        perks["player_damage"] *= 1.12
        if hasattr(game, "neon_fx"):
            game.neon_fx.kick(1.2)
    elif key == "psycho_reactor":
        perks["tower_damage"] *= 1.32
        perks["tower_cooldown"] *= 0.92
        perks["enemy_speed"] *= 1.08
        if hasattr(game, "neon_fx"):
            game.neon_fx.kick(1.6)
    elif key == "boss_melter":
        perks["boss_damage"] = perks.get("boss_damage", 1.0) * 1.35
    elif key == "combat_boots":
        perks["player_speed"] *= 1.10
        perks["dash_cd"] *= 0.86
    elif key == "phase_dash":
        perks["dash_power"] *= 1.22
        perks["dash_cd"] *= 0.78
    elif key == "boss_mark":
        perks["boss_damage"] = perks.get("boss_damage", 1.0) * 1.18
    elif key == "drone_fabricator":
        perks["drone_damage"] = perks.get("drone_damage", 1.0) * 1.22
        perks["drone_chain"] = perks.get("drone_chain", 0) + 1
    elif key == "rail_accelerator":
        perks["railgun_damage"] = perks.get("railgun_damage", 1.0) * 1.28
        perks["railgun_cd"] = perks.get("railgun_cd", 1.0) * 0.82
        perks["railgun_pierce"] = perks.get("railgun_pierce", 0) + 1
    elif key == "phase_detector":
        perks["phase_damage"] = perks.get("phase_damage", 1.0) * 1.45
    elif key == "resource_extractor":
        perks["resource_extractor"] = 1
    elif key == "bounty_contract":
        perks["bounty_gold"] = perks.get("bounty_gold", 1.0) * 1.20
        perks["bounty_hp"] = perks.get("bounty_hp", 1.0) * 1.30
    elif key == "camo_detect":
        perks["camo_detect"] = 1
    elif key == "ap_rounds":
        perks["ap_rounds"] = perks.get("ap_rounds", 0.0) + 0.60
    elif key == "adaptive_ammo":
        perks["tower_vs_armored"] = perks.get("tower_vs_armored", 1.0) * 1.30
    elif key == "emp_surge":
        perks["emp_surge"] = 1
    # NEW
    elif key == "air_superiority":
        perks["air_damage"] = perks.get("air_damage", 1.0) * 1.4
    elif key == "berserker_rage":
        perks["berserker_rage"] = 1.5
    elif key == "shield_breaker":
        perks["shield_breaker"] = 2.0
    elif key == "support_network":
        perks["support_network"] = 1.15
    elif key == "mortar_barrage":
        perks["mortar_barrage"] = 1
    elif key == "weather_control":
        perks["weather_control"] = 1
    elif key == "golden_touch":
        perks["golden_touch_waves"] = perks.get("golden_touch_waves", 0) + 2
    elif key == "holo_decoy":
        perks["holo_decoy"] = 1
    elif key == "reflective_shield":
        perks["reflective_shield"] = 0.2
    elif key == "elite_hunter":
        perks["elite_hunter"] = 50
    elif key == "air_strike":
        perks["air_strike"] = 1
    elif key == "tower_link":
        perks["tower_link"] = 0.1
    elif key == "adrenaline":
        perks["adrenaline"] = 1
    elif key == "magnetic_field":
        perks["magnetic_field"] = 0.3
    elif key == "gemini":
        perks["gemini"] = 1