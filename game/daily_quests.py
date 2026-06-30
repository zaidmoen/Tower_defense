"""Daily quest system for Sentinel Route Reborn.

Provides deterministic quests per date and tracks progress via typed events.
State is persisted in save.json under a "daily_quests" key.
"""
from __future__ import annotations

import datetime
import json
import random
from pathlib import Path

from .entities import FloatingText
from .settings import SAVE_PATH

QuestTemplate = tuple[str, str, int, int]


class DailyQuest:
    """Single daily quest with key, description, target, reward, and progress."""

    def __init__(self, key: str, description: str, target: int, reward: int, progress: int = 0):
        self.key = key
        self.desc = description
        self.target = target
        self.reward = reward
        self.progress = progress

    def is_complete(self) -> bool:
        return self.progress >= self.target

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "desc": self.desc,
            "target": self.target,
            "reward": self.reward,
            "progress": self.progress,
        }


class DailyQuestSystem:
    """Manages daily quests generation, event progress, and rewards."""

    QUEST_TEMPLATES: list[QuestTemplate] = [
        ("kills", "Kill {} enemies", 50, 20),
        ("builds", "Build {} towers", 5, 15),
        ("gold_collected", "Collect {} gold", 300, 25),
        ("boss_kills", "Kill {} bosses", 2, 30),
        ("orbital_used", "Use orbital strike {} times", 3, 20),
        ("flying_kills", "Kill {} flying enemies", 10, 35),
        ("upgrades", "Upgrade {} towers", 4, 25),
    ]

    def __init__(self) -> None:
        self.save_path = Path(SAVE_PATH)
        self.today = datetime.date.today().isoformat()
        self.quests: list[DailyQuest] = []
        self.completed: set[str] = set()
        self._load_or_generate_today()

    def _seed_for_today(self) -> int:
        y, m, d = datetime.date.today().year, datetime.date.today().month, datetime.date.today().day
        return y * 10000 + m * 100 + d

    def _load_save(self) -> dict:
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_save(self, data: dict) -> None:
        try:
            self.save_path.parent.mkdir(parents=True, exist_ok=True)
            self.save_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _daily_blob(self, data: dict) -> dict:
        dq = data.get("daily_quests")
        if not isinstance(dq, dict):
            dq = {}
            data["daily_quests"] = dq
        return dq

    def _generate_quests(self) -> list[DailyQuest]:
        rng = random.Random(self._seed_for_today())
        selected = rng.sample(self.QUEST_TEMPLATES, 3)
        return [DailyQuest(key, desc.format(target), target, reward) for key, desc, target, reward in selected]

    def _load_or_generate_today(self) -> None:
        data = self._load_save()
        dq = self._daily_blob(data)
        if dq.get("date") == self.today and isinstance(dq.get("quests"), list):
            quests: list[DailyQuest] = []
            for raw in dq["quests"]:
                if not isinstance(raw, dict):
                    continue
                key = raw.get("key")
                desc = raw.get("desc")
                target = raw.get("target")
                reward = raw.get("reward")
                progress = raw.get("progress", 0)
                if not isinstance(key, str) or not isinstance(desc, str):
                    continue
                if not isinstance(target, int) or not isinstance(reward, int):
                    continue
                if not isinstance(progress, int):
                    progress = 0
                quests.append(DailyQuest(key, desc, target, reward, max(0, progress)))
            if quests:
                self.quests = quests
                completed = dq.get("completed", [])
                if isinstance(completed, list):
                    self.completed = {k for k in completed if isinstance(k, str)}
                return
        self.quests = self._generate_quests()
        self.completed = set()
        self.persist()

    def persist(self) -> None:
        data = self._load_save()
        dq = self._daily_blob(data)
        dq["date"] = self.today
        dq["quests"] = [q.to_dict() for q in self.quests]
        dq["completed"] = sorted(self.completed)
        data["daily_quests"] = dq
        self._write_save(data)

    def track_event(self, event: str, amount: int = 1) -> None:
        if amount <= 0:
            return
        changed = False
        for q in self.quests:
            if q.key == event and not q.is_complete():
                q.progress = min(q.target, q.progress + amount)
                changed = True
        if changed:
            self.persist()

    def update(self, dt: float, game) -> None:
        del dt
        changed = False
        for q in self.quests:
            if q.is_complete() and q.key not in self.completed:
                self.completed.add(q.key)
                changed = True
                game.gold += q.reward
                if hasattr(game, "texts") and hasattr(game, "player"):
                    game.texts.append(FloatingText(
                        game.player.x,
                        game.player.y - 20,
                        f"Quest complete! +${q.reward}",
                        (255, 211, 115),
                        life=1.5,
                        max_life=1.5,
                    ))
                if hasattr(game, "audio"):
                    game.audio.play("card")
        if changed:
            self.persist()