from __future__ import annotations

from .entities import Enemy, Tower
from .utils import dist

SYNERGY_RANGE = 140

SYNERGY_LABELS = {
    "cryo_sniper": "Cryo + Rail: +45% dmg vs slowed",
    "tesla_laser": "Tesla + Laser: kill chains",
    "rocket_cryo": "Rocket + Cryo: frost splash",
    "blaster_cryo": "Blaster + Cryo: chill rounds",
    "rocket_poison": "Rocket + Venom: toxic blast",
    "drone_tesla": "Drone + Tesla: arc drones",
    "drone_laser": "Drone + Laser: focus fire",
}


def tower_kinds_near(towers: list[Tower], tower: Tower) -> set[str]:
    kinds: set[str] = {tower.kind}
    for other in towers:
        if other.pad_index == tower.pad_index:
            continue
        if dist((tower.x, tower.y), (other.x, other.y)) <= SYNERGY_RANGE:
            kinds.add(other.kind)
    return kinds


def active_synergies(towers: list[Tower]) -> list[str]:
    found: list[str] = []
    kinds = {t.kind for t in towers}
    pairs = [
        ({"cryo", "sniper"}, "cryo_sniper"),
        ({"tesla", "laser"}, "tesla_laser"),
        ({"rocket", "cryo"}, "rocket_cryo"),
        ({"blaster", "cryo"}, "blaster_cryo"),
        ({"drone", "tesla"}, "drone_tesla"),
        ({"drone", "laser"}, "drone_laser"),
    ]
    for need, key in pairs:
        if need.issubset(kinds):
            found.append(key)
    return found


def sniper_bonus_vs_slow(nearby: set[str], enemy: Enemy) -> float:
    if "cryo" in nearby and "sniper" in nearby and enemy.slow_factor < 0.98:
        return 1.45
    return 1.0


def blaster_cryo_active(nearby: set[str]) -> bool:
    return "blaster" in nearby and "cryo" in nearby


def rocket_cryo_active(nearby: set[str]) -> bool:
    return "rocket" in nearby and "cryo" in nearby


def tesla_laser_active(nearby: set[str]) -> bool:
    return "tesla" in nearby and "laser" in nearby


def drone_tesla_active(nearby: set[str]) -> bool:
    return "drone" in nearby and "tesla" in nearby


def drone_laser_active(nearby: set[str]) -> bool:
    return "drone" in nearby and "laser" in nearby