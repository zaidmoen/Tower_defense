import pygame
import math
import random
import sys

# --- Configuration & Constants ---
FPS = 60
PATH_POINTS = [
    (70, -50), (70, 110), (320, 110), (320, 230), (120, 230),
    (120, 420), (460, 420), (460, 290), (760, 290),
    (760, 560), (170, 560), (170, 660), (1360, 660)
]

BLOON_DATA = {
    1: {"color": (255, 30, 30), "speed": 80, "reward": 1, "radius": 14},   # Red
    2: {"color": (50, 100, 255), "speed": 100, "reward": 1, "radius": 15},  # Blue
    3: {"color": (50, 200, 50), "speed": 120, "reward": 1, "radius": 16},  # Green
    4: {"color": (255, 255, 30), "speed": 180, "reward": 1, "radius": 17},  # Yellow
    5: {"color": (255, 100, 200), "speed": 220, "reward": 1, "radius": 18}, # Pink
    6: {"color": (30, 30, 30), "speed": 150, "reward": 1, "radius": 19},    # Black (Takes 2 hits usually, but we'll stick to 1 per layer for simplicity)
}

TOWER_TYPES = {
    "dart": {"name": "Dart Monkey", "cost": 200, "range": 130, "damage": 1, "cooldown": 0.8, "color": (150, 100, 50), "bullet_speed": 500, "proj": "dart"},
    "tack": {"name": "Tack Shooter", "cost": 280, "range": 85, "damage": 1, "cooldown": 1.2, "color": (200, 100, 150), "bullet_speed": 400, "proj": "tack"},
    "bomb": {"name": "Bomb Shooter", "cost": 380, "range": 150, "damage": 1, "cooldown": 1.8, "color": (50, 50, 50), "bullet_speed": 350, "proj": "bomb", "splash": 70},
    "sniper": {"name": "Sniper Monkey", "cost": 350, "range": 9999, "damage": 2, "cooldown": 2.0, "color": (80, 120, 60), "bullet_speed": 0, "proj": "instant"} # bullet_speed 0 = instant hit
}

def distance(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

# --- Classes ---
class Bloon:
    def __init__(self, layer, offset_x=0):
        self.layer = layer
        self.x = PATH_POINTS[0][0] + offset_x
        self.y = PATH_POINTS[0][1]
        self.path_index = 1
        self.alive = True
        self.offset_x = offset_x # Slight jitter to prevent overlapping completely
        self.update_stats()

    def update_stats(self):
        if self.layer in BLOON_DATA:
            data = BLOON_DATA[self.layer]
            self.color = data["color"]
            self.speed = data["speed"]
            self.reward = data["reward"]
            self.radius = data["radius"]

    def take_damage(self, amount, game):
        for _ in range(amount):
            if self.layer > 0:
                game.gold += self.reward
                self.layer -= 1
                if self.layer > 0:
                    self.update_stats()
                else:
                    self.alive = False
                    break

    def update(self, dt):
        if self.path_index >= len(PATH_POINTS):
            self.alive = False
            return self.layer # Reached the end, return remaining layers to subtract from base HP

        target_x = PATH_POINTS[self.path_index][0] + self.offset_x
        target_y = PATH_POINTS[self.path_index][1]
        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.hypot(dx, dy)
        
        step = self.speed * dt
        if dist <= step:
            self.x, self.y = target_x, target_y
            self.path_index += 1
        else:
            self.x += (dx / dist) * step
            self.y += (dy / dist) * step
        return 0

    def draw(self, surface, scale_x, scale_y):
        sx, sy = int(self.x * scale_x), int(self.y * scale_y)
        rx, ry = int(self.radius * scale_x), int(self.radius * 1.2 * scale_y)
        
        # Draw bloon body (ellipse)
        rect = pygame.Rect(sx - rx, sy - ry, rx * 2, ry * 2)
        pygame.draw.ellipse(surface, self.color, rect)
        
        # Highlight for 3D effect
        hl_rect = pygame.Rect(sx - rx + 3, sy - ry + 3, rx * 0.6, ry * 0.6)
        pygame.draw.ellipse(surface, (255, 255, 255, 100), hl_rect)
        
        # Draw string
        pygame.draw.line(surface, (200, 200, 200), (sx, sy + ry), (sx, sy + ry + int(8*scale_y)), 1)
        pygame.draw.line(surface, (200, 200, 200), (sx, sy + ry + int(8*scale_y)), (sx - int(4*scale_x), sy + ry + int(12*scale_y)), 1)
        pygame.draw.line(surface, (200, 200, 200), (sx, sy + ry + int(8*scale_y)), (sx + int(4*scale_x), sy + ry + int(12*scale_y)), 1)

class Tower:
    def __init__(self, x, y, type_id):
        self.x = x
        self.y = y
        self.type_id = type_id
        self.base_data = dict(TOWER_TYPES[type_id])
        self.data = dict(self.base_data)
        self.cooldown = 0
        self.upgrade_level = 0
        self.sell_value = int(self.data["cost"] * 0.7)
        self.upgrade_cost = int(self.data["cost"] * 0.8)

    def upgrade(self):
        if self.upgrade_level < 2:
            self.upgrade_level += 1
            self.data["damage"] += 1
            self.data["range"] += 20
            self.data["cooldown"] *= 0.8
            if "splash" in self.data:
                self.data["splash"] += 15
            self.sell_value += int(self.upgrade_cost * 0.7)
            self.upgrade_cost = int(self.upgrade_cost * 1.5)

    def update(self, dt, bloons, projectiles, game):
        self.cooldown = max(0, self.cooldown - dt)
        if self.cooldown == 0:
            target = None
            # Find furthest bloon in range
            max_progress = -1
            for b in bloons:
                if distance((self.x, self.y), (b.x, b.y)) <= self.data["range"]:
                    progress = b.path_index * 10000 - distance((b.x, b.y), PATH_POINTS[min(b.path_index, len(PATH_POINTS)-1)])
                    if progress > max_progress:
                        max_progress = progress
                        target = b
            
            if target:
                self.cooldown = self.data["cooldown"]
                
                if self.data["proj"] == "tack":
                    # Shoot 8 spikes radially
                    for angle_deg in range(0, 360, 45):
                        angle = math.radians(angle_deg)
                        vx = math.cos(angle) * self.data["bullet_speed"]
                        vy = math.sin(angle) * self.data["bullet_speed"]
                        projectiles.append(Projectile(self.x, self.y, vx, vy, self.data, None))
                elif self.data["proj"] == "instant":
                    # Sniper hits instantly
                    target.take_damage(self.data["damage"], game)
                    # Simple flash particle at target
                    game.particles.append({"x": target.x, "y": target.y, "radius": 20, "life": 0.1, "max_life": 0.1, "color": (255, 255, 200)})
                else:
                    # Dart or Bomb
                    dx = target.x - self.x
                    dy = target.y - self.y
                    dist = math.hypot(dx, dy)
                    if dist > 0:
                        vx = (dx / dist) * self.data["bullet_speed"]
                        vy = (dy / dist) * self.data["bullet_speed"]
                        projectiles.append(Projectile(self.x, self.y, vx, vy, self.data, target))

    def draw(self, surface, scale_x, scale_y):
        sx, sy = int(self.x * scale_x), int(self.y * scale_y)
        rad = int(20 * scale_x)
        
        # Monkey/Tower Base
        pygame.draw.circle(surface, (100, 70, 40), (sx, sy), rad) # Brown base for monkey
        
        # Head/Tower Hat
        pygame.draw.circle(surface, self.data["color"], (sx, sy), int(rad * 0.7))
        
        # Upgrade visuals
        if self.upgrade_level > 0:
            pygame.draw.circle(surface, (255, 215, 0), (sx, sy), rad, 2)
        if self.upgrade_level > 1:
            pygame.draw.circle(surface, (255, 50, 50), (sx, sy), rad+3, 2)

class Projectile:
    def __init__(self, x, y, vx, vy, data, target):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.data = data
        self.target = target
        self.alive = True
        self.pierce = 1
        if data["proj"] == "dart": self.pierce = 2 # Dart can pop 2 bloons
        self.hit_bloons = set()

    def update(self, dt, bloons, particles, game):
        self.x += self.vx * dt
        self.y += self.vy * dt
        
        # Collision
        hit = False
        for b in bloons:
            if b in self.hit_bloons: continue
            if distance((self.x, self.y), (b.x, b.y)) < b.radius + 5:
                hit = True
                self.hit_bloons.add(b)
                
                if "splash" in self.data:
                    # Bomb explodes
                    self.alive = False
                    for splash_b in bloons:
                        if distance((self.x, self.y), (splash_b.x, splash_b.y)) <= self.data["splash"]:
                            splash_b.take_damage(self.data["damage"], game)
                    particles.append({"x": self.x, "y": self.y, "radius": self.data["splash"], "life": 0.2, "max_life": 0.2, "color": (255, 100, 50)})
                    break
                else:
                    # Dart or Tack hits
                    b.take_damage(self.data["damage"], game)
                    particles.append({"x": self.x, "y": self.y, "radius": 8, "life": 0.1, "max_life": 0.1, "color": (200, 200, 200)})
                    self.pierce -= 1
                    if self.pierce <= 0:
                        self.alive = False
                        break

        # Out of bounds
        if self.x < 0 or self.x > 3000 or self.y < 0 or self.y > 2000:
            self.alive = False

    def draw(self, surface, scale_x, scale_y):
        sx, sy = int(self.x * scale_x), int(self.y * scale_y)
        if self.data["proj"] == "tack":
            pygame.draw.circle(surface, (200, 200, 200), (sx, sy), int(3 * scale_x))
        elif self.data["proj"] == "bomb":
            pygame.draw.circle(surface, (30, 30, 30), (sx, sy), int(8 * scale_x))
        else: # Dart
            pygame.draw.line(surface, (200, 150, 100), (sx, sy), (sx + int(self.vx * 0.02 * scale_x), sy + int(self.vy * 0.02 * scale_y)), 3)

class Game:
    def __init__(self):
        pygame.init()
        self.screen_info = pygame.display.Info()
        self.screen_width = self.screen_info.current_w
        self.screen_height = self.screen_info.current_h
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height), pygame.FULLSCREEN | pygame.SCALED)
        pygame.display.set_caption("Bloons TD Clone")
        
        self.scale_x = self.screen_width / 1360.0
        self.scale_y = self.screen_height / 760.0
        
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Comic Sans MS", 22, bold=True)
        self.large_font = pygame.font.SysFont("Comic Sans MS", 48, bold=True)
        
        self.reset_game()

    def reset_game(self):
        self.gold = 650
        self.base_hp = 100
        self.wave = 1
        self.bloons = []
        self.towers = []
        self.projectiles = []
        self.particles = []
        
        self.spawn_timer = 0
        self.bloons_to_spawn = []
        self.wave_active = False
        self.wave_timer = 3.0
        
        self.selected_tower_type = "dart"
        self.selected_placed_tower = None
        self.game_over = False

    def build_wave(self):
        seq = []
        # Simple wave logic
        count = 10 + self.wave * 5
        max_layer = min(5, 1 + self.wave // 3)
        for i in range(count):
            layer = random.randint(1, max_layer)
            # Higher wave = more chance of higher layers
            if self.wave > 5 and random.random() < 0.3:
                layer = min(6, layer + 1)
            seq.append(layer)
        return seq

    def update(self, dt):
        if self.game_over:
            return
            
        if not self.wave_active:
            self.wave_timer -= dt
            if self.wave_timer <= 0:
                self.wave_active = True
                self.bloons_to_spawn = self.build_wave()
                self.spawn_timer = 0
        else:
            if len(self.bloons_to_spawn) > 0:
                self.spawn_timer -= dt
                if self.spawn_timer <= 0:
                    layer = self.bloons_to_spawn.pop(0)
                    # Random offset so bloons don't perfectly overlap
                    offset = random.randint(-15, 15)
                    self.bloons.append(Bloon(layer, offset))
                    self.spawn_timer = max(0.1, 0.8 - (self.wave * 0.05))
            elif len(self.bloons) == 0:
                self.wave_active = False
                self.wave += 1
                self.wave_timer = 5.0
                self.gold += 100 + self.wave * 2
                
        for t in self.towers:
            t.update(dt, self.bloons, self.projectiles, self)
            
        for proj in self.projectiles[:]:
            proj.update(dt, self.bloons, self.particles, self)
            if not proj.alive:
                self.projectiles.remove(proj)
                
        for b in self.bloons[:]:
            dmg = b.update(dt)
            if dmg > 0:
                self.base_hp -= dmg
                self.bloons.remove(b)
                if self.base_hp <= 0:
                    self.game_over = True
            elif not b.alive:
                self.bloons.remove(b)
                
        for p in self.particles[:]:
            p["life"] -= dt
            if p["life"] <= 0:
                self.particles.remove(p)

    def draw(self):
        # Grassy background
        self.screen.fill((90, 190, 70)) 
        
        def scale_pos(x, y):
            return (int(x * self.scale_x), int(y * self.scale_y))
            
        # Draw Path
        if len(PATH_POINTS) > 1:
            scaled_path = [scale_pos(p[0], p[1]) for p in PATH_POINTS]
            # Path outline
            pygame.draw.lines(self.screen, (140, 100, 60), False, scaled_path, int(60 * min(self.scale_x, self.scale_y)))
            # Dirt path
            pygame.draw.lines(self.screen, (200, 160, 100), False, scaled_path, int(52 * min(self.scale_x, self.scale_y)))

        for t in self.towers:
            t.draw(self.screen, self.scale_x, self.scale_y)
            
        for b in self.bloons:
            b.draw(self.screen, self.scale_x, self.scale_y)
            
        for proj in self.projectiles:
            proj.draw(self.screen, self.scale_x, self.scale_y)
            
        # Draw particles using surfaces
        for p in self.particles:
            sx, sy = scale_pos(p["x"], p["y"])
            rad = int(p["radius"] * self.scale_x * (1 - p["life"]/p["max_life"]))
            if rad <= 0: continue
            alpha = int(255 * (p["life"] / p["max_life"]))
            s = pygame.Surface((rad*2, rad*2), pygame.SRCALPHA)
            pygame.draw.circle(s, p["color"] + (alpha,), (rad, rad), rad)
            self.screen.blit(s, (sx - rad, sy - rad))
            
        # --- UI Panel ---
        ui_rect = pygame.Rect(self.screen_width - int(300 * self.scale_x), 0, int(300 * self.scale_x), self.screen_height)
        pygame.draw.rect(self.screen, (130, 90, 50), ui_rect) # Wooden brown
        pygame.draw.line(self.screen, (80, 50, 30), (ui_rect.left, 0), (ui_rect.left, self.screen_height), 5)
        
        # Stats
        texts = [
            f"ROUND: {self.wave}",
            f"HEARTS: {self.base_hp}",
            f"MONEY: ${self.gold}",
            ""
        ]
        
        y_offset = 20
        for text in texts:
            img = self.font.render(text, True, (255, 255, 255))
            # Text shadow
            shadow = self.font.render(text, True, (0, 0, 0))
            self.screen.blit(shadow, (ui_rect.left + 22, y_offset + 2))
            self.screen.blit(img, (ui_rect.left + 20, y_offset))
            y_offset += 40
            
        # Context Menu (Upgrade/Sell or Tower List)
        if self.selected_placed_tower:
            t = self.selected_placed_tower
            # Draw range circle
            sx, sy = scale_pos(t.x, t.y)
            s = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
            pygame.draw.circle(s, (0, 0, 0, 50), (sx, sy), int(t.data["range"] * self.scale_x))
            self.screen.blit(s, (0, 0))
            
            lbl = self.font.render(t.data["name"], True, (255, 255, 200))
            self.screen.blit(lbl, (ui_rect.left + 20, y_offset))
            y_offset += 40
            
            # Upgrade button
            if t.upgrade_level < 2:
                btn_upg = pygame.Rect(ui_rect.left + 20, y_offset, ui_rect.width - 40, 50)
                pygame.draw.rect(self.screen, (50, 150, 50), btn_upg, border_radius=10)
                if self.gold >= t.upgrade_cost:
                    pygame.draw.rect(self.screen, (100, 200, 100), btn_upg, 3, border_radius=10)
                txt = self.font.render(f"Upgrade (${t.upgrade_cost})", True, (255, 255, 255))
                self.screen.blit(txt, (ui_rect.left + 35, y_offset + 10))
            else:
                txt = self.font.render("MAX LEVEL", True, (255, 200, 50))
                self.screen.blit(txt, (ui_rect.left + 35, y_offset + 10))
                
            y_offset += 60
            
            # Sell button
            btn_sell = pygame.Rect(ui_rect.left + 20, y_offset, ui_rect.width - 40, 50)
            pygame.draw.rect(self.screen, (200, 50, 50), btn_sell, border_radius=10)
            pygame.draw.rect(self.screen, (255, 100, 100), btn_sell, 3, border_radius=10)
            txt = self.font.render(f"Sell (${t.sell_value})", True, (255, 255, 255))
            self.screen.blit(txt, (ui_rect.left + 50, y_offset + 10))
            
            y_offset += 70
            
            # Deselect tip
            txt = self.font.render("Right-click to cancel", True, (200, 200, 200))
            self.screen.blit(txt, (ui_rect.left + 20, y_offset))
            
            self.ui_upgrade_rect = btn_upg if t.upgrade_level < 2 else None
            self.ui_sell_rect = btn_sell

        else:
            self.ui_upgrade_rect = None
            self.ui_sell_rect = None
            
            lbl = self.font.render("MONKEYS (1-4):", True, (255, 255, 200))
            self.screen.blit(lbl, (ui_rect.left + 20, y_offset))
            y_offset += 40
            
            keys = list(TOWER_TYPES.keys())
            for i, key in enumerate(keys):
                data = TOWER_TYPES[key]
                color = data["color"]
                cost = data["cost"]
                selected = (self.selected_tower_type == key)
                
                bg_color = (180, 130, 80) if selected else (110, 70, 40)
                btn_rect = pygame.Rect(ui_rect.left + 20, y_offset, ui_rect.width - 40, 50)
                pygame.draw.rect(self.screen, bg_color, btn_rect, border_radius=8)
                if selected:
                    pygame.draw.rect(self.screen, (255, 255, 200), btn_rect, 3, border_radius=8)
                
                pygame.draw.circle(self.screen, color, (ui_rect.left + 45, y_offset + 25), 12)
                txt = self.font.render(f"[{i+1}] {data['name'].split()[0]} (${cost})", True, (255, 255, 255))
                self.screen.blit(txt, (ui_rect.left + 70, y_offset + 10))
                
                y_offset += 60

        # Draw Mouse Build Preview
        mx, my = pygame.mouse.get_pos()
        orig_mx = mx / self.scale_x
        orig_my = my / self.scale_y
        
        if orig_mx < 1360 - 300 and not self.selected_placed_tower:
            data = TOWER_TYPES[self.selected_tower_type]
            pygame.draw.circle(self.screen, data["color"], (mx, my), int(15 * self.scale_x), 2)
            s = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
            color = (255, 255, 255, 50) if self.gold >= data["cost"] else (255, 50, 50, 50)
            pygame.draw.circle(s, color, (mx, my), int(data["range"] * self.scale_x))
            self.screen.blit(s, (0, 0))
            
        if self.game_over:
            s = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
            s.fill((0, 0, 0, 200))
            self.screen.blit(s, (0, 0))
            go_text = self.large_font.render("GAME OVER - Press R to Restart", True, (255, 50, 50))
            self.screen.blit(go_text, (self.screen_width//2 - go_text.get_width()//2, self.screen_height//2))
            
        pygame.display.flip()

    def handle_click(self, pos, button):
        if self.game_over:
            return
            
        mx, my = pos
        orig_mx = mx / self.scale_x
        orig_my = my / self.scale_y
        
        # Right click deselects
        if button == 3:
            self.selected_placed_tower = None
            return

        ui_left_bound = 1360 - 300
        
        # Click on UI
        if orig_mx >= ui_left_bound:
            if self.selected_placed_tower:
                t = self.selected_placed_tower
                if self.ui_upgrade_rect and self.ui_upgrade_rect.collidepoint(mx, my):
                    if self.gold >= t.upgrade_cost:
                        self.gold -= t.upgrade_cost
                        t.upgrade()
                elif self.ui_sell_rect and self.ui_sell_rect.collidepoint(mx, my):
                    self.gold += t.sell_value
                    self.towers.remove(t)
                    self.selected_placed_tower = None
            return

        # Click on playfield
        if orig_mx < ui_left_bound:
            # Check if clicked an existing tower to select it
            clicked_tower = None
            for t in self.towers:
                if distance((orig_mx, orig_my), (t.x, t.y)) < 25:
                    clicked_tower = t
                    break
                    
            if clicked_tower:
                self.selected_placed_tower = clicked_tower
                return
                
            # Otherwise, try to build
            self.selected_placed_tower = None
            data = TOWER_TYPES[self.selected_tower_type]
            if self.gold >= data["cost"]:
                valid = True
                # Check path distance
                for i in range(len(PATH_POINTS)-1):
                    p1 = PATH_POINTS[i]
                    p2 = PATH_POINTS[i+1]
                    l2 = distance(p1, p2)**2
                    if l2 == 0: continue
                    t_proj = max(0, min(1, ((orig_mx - p1[0]) * (p2[0] - p1[0]) + (orig_my - p1[1]) * (p2[1] - p1[1])) / l2))
                    proj_point = (p1[0] + t_proj * (p2[0] - p1[0]), p1[1] + t_proj * (p2[1] - p1[1]))
                    if distance((orig_mx, orig_my), proj_point) < 45: # Can't build on path
                        valid = False
                        break
                
                # Check distance from other towers
                for t in self.towers:
                    if distance((orig_mx, orig_my), (t.x, t.y)) < 30:
                        valid = False
                        break
                        
                if valid:
                    self.gold -= data["cost"]
                    self.towers.append(Tower(orig_mx, orig_my, self.selected_tower_type))

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_r and self.game_over:
                        self.reset_game()
                    elif event.key == pygame.K_1:
                        self.selected_tower_type = "dart"
                        self.selected_placed_tower = None
                    elif event.key == pygame.K_2:
                        self.selected_tower_type = "tack"
                        self.selected_placed_tower = None
                    elif event.key == pygame.K_3:
                        self.selected_tower_type = "bomb"
                        self.selected_placed_tower = None
                    elif event.key == pygame.K_4:
                        self.selected_tower_type = "sniper"
                        self.selected_placed_tower = None
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self.handle_click(event.pos, event.button)
                        
            self.update(dt)
            self.draw()
            
        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    game = Game()
    game.run()
