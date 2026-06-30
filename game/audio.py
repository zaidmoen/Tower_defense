"""Procedural audio synthesis for Sentinel Route Reborn.
All sounds are generated at runtime using the pygame mixer — no external files needed.
Each weapon / tower / UI action has a distinct timbre for satisfying feedback.
"""
from __future__ import annotations

import array
import math
import random

import pygame

# ---------------------------------------------------------------------------
# Low-level synthesis helpers
# ---------------------------------------------------------------------------

def _tone(freq: float, ms: int, volume: float = 0.35, decay: bool = True,
           wave: str = "sine") -> pygame.mixer.Sound | None:
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
    except Exception:
        return None
    rate = 22050
    n = int(rate * ms / 1000)
    buf = array.array("h")
    for i in range(n):
        t = i / rate
        env = ((1 - i / n) ** 2) if decay else 1.0
        if wave == "square":
            raw = 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0
        elif wave == "saw":
            raw = 2.0 * ((freq * t) % 1.0) - 1.0
        else:
            raw = math.sin(2 * math.pi * freq * t)
        sample = int(32767 * volume * env * raw)
        buf.append(max(-32767, min(32767, sample)))
    return pygame.mixer.Sound(buffer=buf)


def _noise_burst(ms: int, volume: float = 0.2,
                 low_pass: float = 1.0) -> pygame.mixer.Sound | None:
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
    except Exception:
        return None
    rate = 22050
    n = int(rate * ms / 1000)
    buf = array.array("h")
    prev = 0.0
    for i in range(n):
        env = (1 - i / n) ** 2
        raw = random.random() * 2 - 1
        prev = prev * low_pass + raw * (1 - low_pass)
        sample = int(32767 * volume * env * prev)
        buf.append(max(-32767, min(32767, sample)))
    return pygame.mixer.Sound(buffer=buf)


def _sweep(freq_start: float, freq_end: float, ms: int,
           volume: float = 0.25) -> pygame.mixer.Sound | None:
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
    except Exception:
        return None
    rate = 22050
    n = int(rate * ms / 1000)
    buf = array.array("h")
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = freq_start + (freq_end - freq_start) * t
        phase += 2 * math.pi * freq / rate
        env = (1 - t) ** 1.5
        sample = int(32767 * volume * env * math.sin(phase))
        buf.append(max(-32767, min(32767, sample)))
    return pygame.mixer.Sound(buffer=buf)


def _chord(freqs: list[float], ms: int, volume: float = 0.22,
           decay: bool = True) -> pygame.mixer.Sound | None:
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
    except Exception:
        return None
    rate = 22050
    n = int(rate * ms / 1000)
    buf = array.array("h")
    norm = 1.0 / len(freqs)
    for i in range(n):
        t = i / rate
        env = ((1 - i / n) ** 1.8) if decay else 1.0
        raw = sum(math.sin(2 * math.pi * f * t) for f in freqs) * norm
        sample = int(32767 * volume * env * raw)
        buf.append(max(-32767, min(32767, sample)))
    return pygame.mixer.Sound(buffer=buf)


# ---------------------------------------------------------------------------
# AudioManager
# ---------------------------------------------------------------------------

class AudioManager:
    """Manages all procedural sound effects for the game."""

    def __init__(self) -> None:
        self.enabled = True
        self.volume = 0.7
        self.music_volume = 0.3
        self._cache: dict[str, pygame.mixer.Sound | None] = {}
        self._build()
        # Load background music (if file exists)
        try:
            pygame.mixer.music.load("assets/music/ambient.ogg")
            pygame.mixer.music.set_volume(self.music_volume)
        except:
            pass

    def _build(self) -> None:
        self._cache = {
            "shoot":            _tone(880, 45, 0.12),
            "shoot_heavy":      _noise_burst(90, 0.22, low_pass=0.65),
            "shotgun":          _noise_burst(120, 0.28, low_pass=0.45),
            "railgun_charge":   _sweep(200, 900, 90, 0.22),
            "laser_tick":       _tone(1200, 55, 0.06, decay=False),
            "venom_spit":       _tone(320, 60, 0.14, wave="saw"),
            "blaster_fire":     _noise_burst(55, 0.18, low_pass=0.72),
            "rocket_boom":      _noise_burst(160, 0.35, low_pass=0.3),
            "cryo_freeze":      _tone(540, 80, 0.14, decay=True),
            "tesla_zap":        _sweep(60, 440, 50, 0.20),
            "drone_launch":     _tone(660, 55, 0.13, wave="square"),
            "hit":              _tone(520, 35, 0.15),
            "kill":             _tone(340, 80, 0.22),
            "enemy_pop":        _noise_burst(40, 0.16, low_pass=0.9),
            "boss_kill":        _tone(160, 200, 0.35, decay=True),
            "card_click":       _tone(660, 30, 0.12),
            "card":             _chord([523, 659, 784], 130, 0.25),
            "upgrade_hum":      _chord([392, 494, 587, 740], 100, 0.22),
            "build":            _tone(660, 60, 0.20),
            "upgrade":          _chord([523, 659, 784], 80, 0.22),
            "wave":             _tone(440, 150, 0.28),
            "boss_warn":        _tone(110, 280, 0.32),
            "explosion":        _noise_burst(120, 0.28, low_pass=0.4),
            "ui":               _tone(1200, 30, 0.10, decay=False),
            "hurt":             _tone(90, 140, 0.30),
            "victory":          _chord([523, 659, 784, 1047], 400, 0.30, decay=False),
            "overclock":        _sweep(300, 1200, 110, 0.20),
            "gold_rush":        _chord([392, 523, 659], 90, 0.20),
        }

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        if not on:
            pygame.mixer.music.stop()
        else:
            self.play_music()

    def play(self, name: str) -> None:
        if not self.enabled:
            return
        snd = self._cache.get(name)
        if snd is None:
            return
        try:
            snd.set_volume(self.volume)
            snd.play()
        except Exception:
            pass

    def play_weapon(self, weapon: str) -> None:
        mapping = {
            "rifle":   "shoot",
            "shotgun": "shotgun",
            "railgun": "railgun_charge",
            "venom":   "venom_spit",
        }
        self.play(mapping.get(weapon, "shoot"))

    def play_tower(self, kind: str) -> None:
        mapping = {
            "blaster": "blaster_fire",
            "sniper":  "railgun_charge",
            "cryo":    "cryo_freeze",
            "rocket":  "rocket_boom",
            "tesla":   "tesla_zap",
            "laser":   "laser_tick",
            "drone":   "drone_launch",
            "scanner": "cryo_freeze",
        }
        self.play(mapping.get(kind, "shoot"))

    def play_music(self, loop: bool = True) -> None:
        if self.enabled and pygame.mixer.music.get_busy() == 0:
            try:
                pygame.mixer.music.play(-1 if loop else 0)
            except:
                pass

    def stop_music(self) -> None:
        pygame.mixer.music.stop()