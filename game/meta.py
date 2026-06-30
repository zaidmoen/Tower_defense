from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Achievement:
    id: str
    title: str
    desc: str
    reward: int  # cores


ACHIEVEMENTS: list[Achievement] = [
    Achievement("first_run", "First Deployment", "Complete your first run.", 5),
    Achievement("wave_5", "Route Defender", "Reach wave 5.", 10),
    Achievement("wave_10", "Veteran Sentinel", "Reach wave 10.", 20),
    Achievement("wave_15", "Iron Route", "Reach wave 15.", 35),
    Achievement("victory", "Route Secured", "Clear wave 20 and win the run.", 80),
    Achievement("boss_slayer", "Boss Breaker", "Destroy your first boss.", 15),
    Achievement("boss_5", "Boss Hunter", "Destroy 5 bosses in one run.", 25),
    Achievement("kills_100", "Centurion", "100 lifetime kills.", 15),
    Achievement("kills_500", "Exterminator", "500 lifetime kills.", 40),
    Achievement("kills_1000", "Annihilator", "1000 lifetime kills.", 75),
    Achievement("tower_10", "Fortress Builder", "Build 10 towers in one run.", 12),
    Achievement("gold_1000", "War Economy", "Hold $1000 gold in one run.", 18),
    Achievement("no_leak", "Perfect Wave", "Clear a wave without base damage.", 20),
    Achievement("cards_8", "Protocol Master", "Take 8 cards in one run.", 22),
    Achievement("hard_win", "Hard Mode Victor", "Win on Hard difficulty.", 100),
    Achievement("nightmare_win", "Nightmare Protocol", "Win on Nightmare difficulty.", 160),
    Achievement("synergy", "Synergy Engineer", "Activate 3 tower synergies in one run.", 15),
    Achievement("drone_swarm", "Autonomous Grid", "Build 4 Drone Hives in one run.", 25),
    Achievement("orbital_10", "Orbital Rain", "Land 10 orbital strikes in one run.", 12),
    Achievement("elite_20", "Elite Purge", "Kill 20 elite enemies lifetime.", 30),
    # NEW
    Achievement("airborne_killer", "Sky Guardian", "Kill 100 flying enemies.", 30),
    Achievement("support_master", "Team Player", "Place 5 Support Drones in one run.", 25),
    Achievement("mortar_master", "Artillery Expert", "Build 5 Mortars in one run.", 20),
    Achievement("weather_warrior", "Storm Chaser", "Win a run with all weather effects active.", 40),
    Achievement("daily_champion", "Daily Dominator", "Complete a daily challenge with a score over 5000.", 50),
]


@dataclass
class MetaUpgrade:
    id: str
    name: str
    desc: str
    max_level: int
    base_cost: int


META_UPGRADES: list[MetaUpgrade] = [
    MetaUpgrade("start_gold", "War Chest", "+30 starting gold / level", 5, 12),
    MetaUpgrade("base_hp", "Fortify Base", "+1 max base HP / level", 4, 22),
    MetaUpgrade("operator_dmg", "Combat Drills", "+4% operator damage / level", 5, 18),
    MetaUpgrade("tower_dmg", "Arsenal Tuning", "+5% tower damage / level", 5, 18),
    MetaUpgrade("interest", "Supply Lines", "+8 end-wave gold / level", 4, 15),
    MetaUpgrade("orbital", "Orbital Cache", "-8% orbital cooldown / level", 3, 25),
]


def upgrade_cost(upgrade: MetaUpgrade, current_level: int) -> int:
    return upgrade.base_cost + current_level * 8


def default_meta() -> dict:
    return {
        "cores": 0,
        "upgrade_levels": {u.id: 0 for u in META_UPGRADES},
        "achievements": [],
        "lifetime_bosses": 0,
        "lifetime_elites": 0,
        "lifetime_orbital": 0,
        "lifetime_airborne": 0,
    }


def _safe_int(value: object, default: int = 0, lo: int = 0, hi: int = 999_999_999) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, number))


def merge_meta(data: dict) -> dict:
    meta = default_meta()
    data = data if isinstance(data, dict) else {}
    meta["cores"] = _safe_int(data.get("cores", 0), hi=999_999)
    meta["lifetime_bosses"] = _safe_int(data.get("lifetime_bosses", 0))
    meta["lifetime_elites"] = _safe_int(data.get("lifetime_elites", 0))
    meta["lifetime_orbital"] = _safe_int(data.get("lifetime_orbital", 0))
    meta["lifetime_airborne"] = _safe_int(data.get("lifetime_airborne", 0))

    valid_achievements = {ach.id for ach in ACHIEVEMENTS}
    achievements = data.get("achievements", [])
    if isinstance(achievements, list):
        cleaned = []
        for ach_id in achievements:
            if isinstance(ach_id, str) and ach_id in valid_achievements and ach_id not in cleaned:
                cleaned.append(ach_id)
        meta["achievements"] = cleaned

    levels = data.get("upgrade_levels", {})
    levels = levels if isinstance(levels, dict) else {}
    for u in META_UPGRADES:
        meta["upgrade_levels"][u.id] = _safe_int(levels.get(u.id, 0), hi=u.max_level)
    return meta


def meta_start_bonuses(levels: dict[str, int]) -> dict[str, float]:
    return {
        "start_gold": levels.get("start_gold", 0) * 30,
        "base_hp": levels.get("base_hp", 0),
        "operator_dmg": 1 + levels.get("operator_dmg", 0) * 0.04,
        "tower_dmg": 1 + levels.get("tower_dmg", 0) * 0.05,
        "interest": levels.get("interest", 0) * 8,
        "orbital_cd": max(0.55, 1 - levels.get("orbital", 0) * 0.08),
    }


def cores_for_run(wave: int, kills: int, victory: bool, difficulty: str) -> int:
    mult = {"easy": 0.8, "normal": 1.0, "hard": 1.35, "nightmare": 1.8}.get(difficulty, 1.0)
    base = wave * 3 + kills // 4
    if victory:
        base += 50
    return max(5, int(base * mult))


def check_achievements(game: object, meta: dict) -> list[Achievement]:
    unlocked = set(meta.get("achievements", []))
    new: list[Achievement] = []
    syns = 0
    try:
        from .synergies import active_synergies
        syns = len(active_synergies(game.towers_group))
    except Exception:
        pass

    conditions: dict[str, bool] = {
        "first_run": getattr(game, "total_runs", 0) >= 1 and getattr(game, "state", "") in ("game_over", "victory"),
        "wave_5": game.wave >= 5,
        "wave_10": game.wave >= 10,
        "wave_15": game.wave >= 15,
        "victory": game.state == "victory",
        "boss_slayer": meta.get("lifetime_bosses", 0) >= 1,
        "boss_5": getattr(game, "boss_kills_run", 0) >= 5,
        "kills_100": game.total_kills >= 100,
        "kills_500": game.total_kills >= 500,
        "kills_1000": game.total_kills >= 1000,
        "tower_10": len(game.towers_group) >= 10,
        "gold_1000": game.gold >= 1000,
        "no_leak": getattr(game, "wave_no_leak", False),
        "cards_8": len(game.owned_card_keys) >= 8,
        "hard_win": game.state == "victory" and getattr(game, "difficulty", "normal") == "hard",
        "nightmare_win": game.state == "victory" and getattr(game, "difficulty", "normal") == "nightmare",
        "synergy": syns >= 3,
        "drone_swarm": sum(1 for t in game.towers_group if t.kind == "drone") >= 4,
        "orbital_10": meta.get("lifetime_orbital", 0) >= 10,
        "elite_20": meta.get("lifetime_elites", 0) >= 20,
        # NEW
        "airborne_killer": meta.get("lifetime_airborne", 0) >= 100,
        "support_master": sum(1 for t in game.towers_group if t.kind == "support") >= 5,
        "mortar_master": sum(1 for t in game.towers_group if t.kind == "mortar") >= 5,
        "weather_warrior": getattr(game, "weather_all_effects", False),
        "daily_champion": getattr(game, "state", "") == "victory" and getattr(game, "game_mode", "") == "daily" and game.score >= 5000,
    }
    for ach in ACHIEVEMENTS:
        if ach.id in unlocked:
            continue
        if conditions.get(ach.id, False):
            new.append(ach)
            meta["achievements"].append(ach.id)
            meta["cores"] = meta.get("cores", 0) + ach.reward
    return new