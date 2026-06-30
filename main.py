from __future__ import annotations

import sys

try:
    import pygame  # noqa: F401
except ImportError:
    print("pygame-ce is not installed.")
    print("Run this command first:")
    print("python -m pip install pygame-ce")
    sys.exit(1)

from game.core import Game


if __name__ == "__main__":
    Game().run()
