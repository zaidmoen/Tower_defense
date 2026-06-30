"""Weather system for Sentinel Route Reborn."""
import random

class WeatherSystem:
    def __init__(self):
        self.types = ["clear", "rain", "fog", "storm"]
        self.current = "clear"
        self.timer = 0
        self.duration = random.randint(20, 50)
        self.effects_activated = set()

    def update(self, dt: float):
        self.timer -= dt
        if self.timer <= 0:
            self.current = random.choice(self.types)
            self.duration = random.randint(20, 50)
            self.timer = self.duration
            self.effects_activated.add(self.current)

    def get_effect(self):
        return self.current

    def has_effect(self, effect):
        return effect in self.effects_activated