"""Game mode definitions and runtime helpers for Sentinel Route Reborn."""
from __future__ import annotations

from .settings import DIFFICULTIES

MODE_NAMES: dict[str, str] = {
    "normal":     "Normal",
    "apopalypse": "Apopalypse",
    "deflation":  "Deflation",
    "daily":      "Daily Challenge",
}

MODE_DESCRIPTIONS: dict[str, str] = {
    "normal": "Standard run. Waves pause between clears. Build, upgrade, and survive.",
    "apopalypse": "No rest. The next wave begins 5 seconds after the last enemy falls. No cards.",
    "deflation": "You start with $800 and earn no gold from kills or waves. Survive 10 waves.",
    "daily": "Today's seeded run. Same enemies, same cards for everyone. Local leaderboard.",
}

MODE_COLORS: dict[str, tuple[int, int, int]] = {
    "normal":     (102, 185, 255),
    "apopalypse": (255, 95,  115),
    "deflation":  (255, 211, 115),
    "daily":      (118, 255, 210),
}

DEFLATION_WAVES = 10

def apply_mode(game: object, mode: str) -> None:
    if mode == "apopalypse":
        _apply_apopalypse(game)
    elif mode == "deflation":
        _apply_deflation(game)

def _apply_apopalypse(game: object) -> None:
    game.wave_break_duration = 5.0
    game.skip_cards = True
    game.apo_spawn_extra = 4

def _apply_deflation(game: object) -> None:
    game.gold = 800
    game.deflation_mode = True
    game.skip_cards = True
    game.perks["gold_bonus"] = 0.0
    game.perks["interest_bonus"] = -9999

def check_mode_victory(game: object) -> bool:
    mode = getattr(game, "game_mode", "normal")
    if mode == "deflation":
        return game.wave >= DEFLATION_WAVES
    from .settings import VICTORY_WAVE
    return game.wave >= VICTORY_WAVE