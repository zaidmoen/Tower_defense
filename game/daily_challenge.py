"""Daily Challenge system for Sentinel Route Reborn.
Uses today's date as a seed so every player gets the same wave sequence and
card offerings. Results are stored locally in save.json under a "daily" key.
"""
from __future__ import annotations

import datetime
import json
import random
from pathlib import Path

from .settings import SAVE_PATH


# ---------------------------------------------------------------------------
# Seed helpers
# ---------------------------------------------------------------------------

def get_daily_seed() -> int:
    """Return a deterministic integer seed based on today's date (UTC)."""
    today = datetime.date.today()
    return today.year * 10000 + today.month * 100 + today.day


def today_str() -> str:
    """Return today's date as YYYY-MM-DD string."""
    return datetime.date.today().isoformat()


# ---------------------------------------------------------------------------
# Daily RNG wrapper
# ---------------------------------------------------------------------------

class DailyRng:
    """Thin wrapper around random.Random seeded with today's daily seed.

    Use separate instances for wave spawning and card rolling so they
    don't interfere with each other.
    """

    def __init__(self, purpose: str = "wave") -> None:
        seed = get_daily_seed()
        # Different sub-seeds per purpose keeps wave/card streams independent
        sub = {"wave": 0, "card": 1, "modifier": 2}.get(purpose, 3)
        self._rng = random.Random(seed + sub * 999983)

    def random(self) -> float:
        return self._rng.random()

    def choice(self, seq: list) -> object:
        return self._rng.choice(seq)

    def choices(self, population: list, weights: list | None = None, k: int = 1) -> list:
        return self._rng.choices(population, weights=weights, k=k)

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def uniform(self, a: float, b: float) -> float:
        return self._rng.uniform(a, b)

    def shuffle(self, seq: list) -> None:
        self._rng.shuffle(seq)


# ---------------------------------------------------------------------------
# Spawn-queue override for daily runs
# ---------------------------------------------------------------------------

_DAILY_WAVE_KINDS = [
    "grunt", "runner", "swarm", "brute", "armored",
    "shield", "healer", "splitter", "phase",
]


def generate_daily_spawn_queue(wave: int, daily_rng: DailyRng) -> list[str]:
    """Return a seeded spawn queue for the given wave number."""
    amount = 7 + wave * 2
    if wave % 5 == 0:
        amount += 4

    queue: list[str] = []
    for i in range(amount):
        r = daily_rng.random()
        if wave >= 9 and r < 0.08:
            queue.append("phase")
        elif wave >= 8 and r < 0.12:
            queue.append("healer")
        elif wave >= 6 and r < 0.18:
            queue.append("armored")
        elif wave >= 4 and r < 0.25:
            queue.append("swarm")
        elif wave >= 7 and r < 0.30:
            queue.append("shield")
        elif wave >= 5 and r < 0.36:
            queue.append("brute")
        elif wave >= 3 and r < 0.45:
            queue.append("runner")
        elif wave >= 6 and r < 0.50:
            queue.append("splitter")
        else:
            queue.append("grunt")
    if wave % 5 == 0:
        queue.append("boss")
    return queue


def generate_daily_cards(owned: set[str], daily_rng: DailyRng, count: int = 3) -> list:
    """Return a seeded card selection using the daily RNG."""
    from .cards import CARD_POOL
    pool = [c for c in CARD_POOL if c.key not in owned or c.rarity != "LEGENDARY"]
    if len(pool) < count:
        pool = list(CARD_POOL)
    available = list(pool)
    weights = [c.weight for c in available]
    picks: list = []
    for _ in range(count):
        if not available:
            break
        choice = daily_rng.choices(available, weights=weights, k=1)[0]
        idx = available.index(choice)
        picks.append(choice)
        available.pop(idx)
        weights.pop(idx)
    return picks


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load_daily_best() -> dict:
    """Load daily challenge data from save file. Returns {} on error."""
    try:
        data = json.loads(Path(SAVE_PATH).read_text(encoding="utf-8"))
        return data.get("daily", {})
    except Exception:
        return {}


def save_daily_result(score: int, wave: int) -> None:
    """Save daily challenge result to save.json if it's a personal best."""
    save_path = Path(SAVE_PATH)
    try:
        data = json.loads(save_path.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    daily = data.get("daily", {})
    today = today_str()
    entry = daily.get(today, {"score": 0, "wave": 0})
    if score > entry.get("score", 0):
        entry["score"] = score
        entry["wave"] = wave
        daily[today] = entry
        data["daily"] = daily
        try:
            save_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass


def get_daily_best_today() -> tuple[int, int]:
    """Return (best_score, best_wave) for today's daily challenge."""
    daily = load_daily_best()
    entry = daily.get(today_str(), {})
    return entry.get("score", 0), entry.get("wave", 0)


def is_daily_completed_today() -> bool:
    """Return True if the player has already submitted a result today."""
    daily = load_daily_best()
    return today_str() in daily