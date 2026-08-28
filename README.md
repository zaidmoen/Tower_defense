<div align="center">
  <img src="assets/banner.png" alt="Sentinel Route TD Banner" width="100%">

  # Sentinel Route TD

  *A fast sci-fi tower defense game built in Python with Tkinter.*
</div>

---

## Overview

Sentinel Route TD combines classic tower defense decisions with direct operator control. Defend the core against escalating mechanized waves by placing upgradeable towers, merging platforms, swapping weapons, and using emergency active abilities.

## Features

- **Hybrid combat:** Move the operator directly, aim with the mouse, and fire three weapon loadouts.
- **Six tower types:** Blaster, Rail, Cryo, Rocket, Tesla, and Laser platforms each have a distinct combat role.
- **Tower operations:** Upgrade, merge, sell, and cycle targeting between First, Strong, and Last.
- **Advanced threats:** Swift enemies, armored Brutes, Ghost dodges, shielded Wardens, Splitters, and boss waves.
- **Active abilities:** Orbital Strike delivers high-impact area damage, while Shield Pulse repairs the core and slows nearby threats.
- **Run progression:** Best score and best wave are saved locally in `sentinel_route_progress.json`.

## Installation

1. Clone the repository:

   ```bash
   git clone https://github.com/zaidmoen/Tower_defense.git
   cd Tower_defense
   ```

2. Run with Python 3.10 or newer:

   ```bash
   python main.py
   ```

No external game libraries are required for the main Tkinter version.

## Controls

- **Move:** `WASD` or arrow keys
- **Aim and shoot:** Mouse move and left click
- **Build:** Select a tower from the panel, then left click a glowing grid pad
- **Select tower:** Left click a built platform
- **Cancel or deselect:** Right click
- **Weapons:** `1` Pulse Rifle, `2` Venom Launcher, `3` Plasma Shotgun
- **Abilities:** `E` Orbital Strike, `Q` Shield Pulse
- **Tower ops:** `U` Upgrade, `M` Merge, `T` Target Mode, `X` Sell
- **Operator upgrades:** `J` Damage, `K` Cadence, `L` Mobility, `O` Toxin, `I` Fusion
- **Simulation:** `P` Pause, `R` Restart after game over, `F11` fullscreen toggle, `Esc` exit fullscreen

## Optional Pygame Prototype

`pygame_main.py` is a separate prototype inspired by Bloons TD mechanics. It requires Pygame:

```bash
pip install pygame
python pygame_main.py
```

---

Mission briefing over. Defend the core, Commander.
