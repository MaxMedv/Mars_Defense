import math

import pygame

from entities import (
    BuilderDrone,
    Bullet,
    CannonTower,
    ConstructionSite,
    EmpPulse,
    Enemy,
    FloatingText,
    Generator,
    LaserBeam,
    Railgun,
    RepairDrone,
    RepairDroneYard,
)
from settings import (
    CRATERS,
    CYAN,
    DARK_MARS,
    DUST_SPECKS,
    ENEMY_PATH,
    FPS,
    GREEN,
    HEIGHT,
    MARS,
    MARS_DUST,
    MARS_LIGHT,
    MARS_SHADOW,
    MUTED,
    ORANGE,
    PANEL,
    PANEL_LINE,
    PATH,
    PATH_EDGE,
    PURPLE,
    RED,
    ROCKS,
    WHITE,
    WIDTH,
    YELLOW,
)
from utils import distance, load_font


BUILDINGS = {
    "cannon": CannonTower,
    "generator": Generator,
    "railgun": Railgun,
    "repair_yard": RepairDroneYard,
}

MAX_BASE_HP = 14
BASE_REPAIR_COST = 45
BASE_REPAIR_AMOUNT = 4


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Оборона Марса")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = load_font(22)
        self.small_font = load_font(17)
        self.big_font = load_font(34)
        self.path = ENEMY_PATH
        self.build_area = pygame.Rect(0, 0, 850, HEIGHT)
        self.base_rect = pygame.Rect(850, 228, 120, 144)
        self.panel_rect = pygame.Rect(900, 0, 200, HEIGHT)
        self.base_repair_button = pygame.Rect(925, 548, 145, 30)
        self.craters = CRATERS
        self.rocks = ROCKS
        self.dust_specks = DUST_SPECKS
        self.reset()

    def reset(self) -> None:
        self.money = 145
        self.base_hp = MAX_BASE_HP
        self.wave = 1
        self.score = 0
        self.spawn_left = self.enemies_for_wave(self.wave)
        self.spawn_timer = 1.0
        self.wave_pause = 1.6
        self.boss_spawned_this_wave = False
        self.selected_building = "cannon"
        self.game_over = False
        self.enemies: list[Enemy] = []
        self.weapons: list[CannonTower | Railgun] = []
        self.generators: list[Generator] = []
        self.repair_yards: list[RepairDroneYard] = []
        self.construction_sites: list[ConstructionSite] = []
        self.builder_drones: list[BuilderDrone] = []
        self.repair_drones: list[RepairDrone] = []
        self.bullets: list[Bullet] = []
        self.beams: list[LaserBeam] = []
        self.emp_pulses: list[EmpPulse] = []
        self.messages: list[FloatingText] = []

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.reset()
                    elif event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_1:
                        self.selected_building = "cannon"
                    elif event.key == pygame.K_2:
                        self.selected_building = "generator"
                    elif event.key == pygame.K_3:
                        self.selected_building = "railgun"
                    elif event.key == pygame.K_4:
                        if self.is_repair_yard_unlocked():
                            self.selected_building = "repair_yard"
                        else:
                            self.add_message("Відкриється після 10 хвилі", pygame.Vector2(450, 125), YELLOW)
                    elif event.key == pygame.K_h:
                        self.repair_base()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)

            self.update(dt)
            self.draw()

        pygame.quit()

    @property
    def buildings(self) -> list[CannonTower | Railgun | Generator | RepairDroneYard]:
        return [*self.weapons, *self.generators, *self.repair_yards]

    @property
    def occupied_objects(self) -> list[CannonTower | Railgun | Generator | RepairDroneYard | ConstructionSite]:
        return [*self.buildings, *self.construction_sites]

    @property
    def selected_class(self) -> type[CannonTower] | type[Generator] | type[Railgun] | type[RepairDroneYard]:
        return BUILDINGS[self.selected_building]

    def handle_click(self, pos: tuple[int, int]) -> None:
        if self.game_over:
            self.reset()
            return

        if self.base_repair_button.collidepoint(pos):
            self.repair_base()
            return

        point = pygame.Vector2(pos)
        if not self.build_area.collidepoint(pos):
            return

        building_class = self.selected_class
        if building_class is RepairDroneYard and not self.is_repair_yard_unlocked():
            self.add_message("Відкриється після 10 хвилі", point, YELLOW)
            return
        if self.money < building_class.COST:
            self.add_message("Бракує кристалів", point, RED)
            return
        if self.is_on_path(point) or self.base_rect.collidepoint(pos):
            self.add_message("Тут будувати не можна", point, RED)
            return
        if any(distance(point, building.pos) < 60 for building in self.occupied_objects):
            self.add_message("Занадто близько", point, RED)
            return

        self.start_construction(pos, building_class)

    def repair_base(self) -> None:
        if self.base_hp >= MAX_BASE_HP:
            self.add_message("База ціла", pygame.Vector2(self.base_repair_button.center), GREEN)
            return
        if self.money < BASE_REPAIR_COST:
            self.add_message("Бракує кристалів", pygame.Vector2(self.base_repair_button.center), RED)
            return
        self.money -= BASE_REPAIR_COST
        self.base_hp = min(MAX_BASE_HP, self.base_hp + BASE_REPAIR_AMOUNT)
        self.add_message(f"+{BASE_REPAIR_AMOUNT} броня", pygame.Vector2(850, 220), GREEN)
        self.add_message(f"-{BASE_REPAIR_COST}", pygame.Vector2(self.base_repair_button.center), YELLOW)

    def is_on_path(self, point: pygame.Vector2) -> bool:
        for start, end in zip(self.path, self.path[1:]):
            a = pygame.Vector2(start)
            b = pygame.Vector2(end)
            segment = b - a
            if not segment.length_squared():
                continue
            t = max(0, min(1, (point - a).dot(segment) / segment.length_squared()))
            closest = a + segment * t
            if distance(point, closest) < 42:
                return True
        return False

    def update(self, dt: float) -> None:
        if self.game_over:
            return

        self.spawn_wave(dt)

        self.update_construction(dt)
        for generator in self.generators:
            income = generator.update(dt)
            if income:
                self.money += income
                self.score += income
                self.add_message(f"+{income}", generator.pos + pygame.Vector2(0, -24), GREEN)
        for yard in self.repair_yards:
            yard.update(dt)
        for enemy in self.enemies:
            enemy.update(dt)
            if enemy.emp_ready:
                self.trigger_emp(enemy)
        for weapon in self.weapons:
            weapon.update(dt, self.enemies, self.bullets, self.beams)
        for bullet in self.bullets:
            bullet.update(dt)
        for beam in self.beams:
            beam.update(dt)
        for pulse in self.emp_pulses:
            pulse.update(dt)
        for drone in self.builder_drones:
            drone.update(dt)
        for drone in self.repair_drones:
            drone.update(dt)
        for message in self.messages:
            message.update(dt)

        for enemy in list(self.enemies):
            if enemy.reached_base:
                self.base_hp -= enemy.base_damage
                self.enemies.remove(enemy)
                self.add_message(f"-{enemy.base_damage} броня", pygame.Vector2(840, 240), RED)
            elif enemy.hp <= 0:
                self.money += enemy.reward
                self.score += enemy.reward
                self.enemies.remove(enemy)
                split_enemies = enemy.split()
                if split_enemies:
                    self.enemies.extend(split_enemies)
                    self.add_message("Слизень ділиться!", enemy.pos.copy(), GREEN)

        self.bullets = [bullet for bullet in self.bullets if not bullet.done]
        self.beams = [beam for beam in self.beams if beam.ttl > 0]
        self.emp_pulses = [pulse for pulse in self.emp_pulses if pulse.ttl > 0]
        self.builder_drones = [drone for drone in self.builder_drones if not drone.done]
        self.repair_drones = [drone for drone in self.repair_drones if not drone.done]
        self.messages = [message for message in self.messages if message.ttl > 0]

        if self.base_hp <= 0:
            self.game_over = True

    def start_construction(
        self,
        pos: tuple[int, int],
        building_class: type[CannonTower] | type[Generator] | type[Railgun] | type[RepairDroneYard],
    ) -> None:
        build_time = self.build_time_for(building_class)
        site = ConstructionSite(pos, building_class, build_time)
        self.construction_sites.append(site)
        self.money -= building_class.COST
        drone_start = self.base_rect.center
        self.builder_drones.append(BuilderDrone(drone_start, site, 0))
        self.builder_drones.append(BuilderDrone(drone_start, site, math.tau / 2))
        self.add_message(f"-{building_class.COST}", site.pos + pygame.Vector2(0, -18), YELLOW)
        self.add_message("Будівництво", site.pos + pygame.Vector2(0, -38), CYAN)

    def build_time_for(
        self,
        building_class: type[CannonTower] | type[Generator] | type[Railgun] | type[RepairDroneYard],
    ) -> float:
        return 1.4 + building_class.COST / 48

    def update_construction(self, dt: float) -> None:
        for site in list(self.construction_sites):
            site.update(dt)
            if site.done:
                building = site.create_building()
                if isinstance(building, Generator):
                    self.generators.append(building)
                elif isinstance(building, RepairDroneYard):
                    self.repair_yards.append(building)
                else:
                    self.weapons.append(building)
                self.construction_sites.remove(site)
                self.add_message("Готово", site.pos + pygame.Vector2(0, -28), GREEN)

    def spawn_wave(self, dt: float) -> None:
        if self.spawn_left <= 0 and not self.enemies:
            self.wave_pause -= dt
            if self.wave_pause <= 0:
                self.wave += 1
                self.spawn_left = self.enemies_for_wave(self.wave)
                self.spawn_timer = 0.5
                self.wave_pause = max(0.85, 2.0 - self.wave * 0.035)
                self.boss_spawned_this_wave = False
                if self.is_boss_wave(self.wave):
                    self.add_message("Бос наближається!", pygame.Vector2(420, 120), RED)
            return

        if self.spawn_left > 0:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.enemies.append(self.create_spawn_enemy())
                self.spawn_left -= 1
                self.spawn_timer = self.spawn_delay()

    def create_spawn_enemy(self) -> Enemy:
        if self.is_boss_wave(self.wave) and not self.boss_spawned_this_wave:
            self.boss_spawned_this_wave = True
            return Enemy(self.path, self.wave, True, Enemy.NORMAL)
        return Enemy(self.path, self.wave, False, self.enemy_type_for_spawn())

    def spawn_delay(self) -> float:
        if self.is_boss_wave(self.wave):
            return max(0.28, 0.68 - self.wave * 0.018)
        return max(0.16, 0.78 - self.wave * 0.045)

    def enemy_type_for_spawn(self) -> str:
        spawned = self.enemies_for_wave(self.wave) - self.spawn_left
        pattern = [
            Enemy.SCORPION,
            Enemy.SLIME,
            Enemy.NORMAL,
            Enemy.ROBOT,
            Enemy.SCORPION,
            Enemy.SLIME,
            Enemy.ROBOT,
            Enemy.SCORPION,
        ]
        if self.is_boss_wave(self.wave):
            pattern = [Enemy.ROBOT, Enemy.SCORPION, Enemy.SLIME, Enemy.ROBOT, Enemy.SCORPION]
        if self.wave < 3:
            pattern = [Enemy.NORMAL, Enemy.SCORPION, Enemy.SLIME, Enemy.SCORPION]
        if self.wave < 2:
            pattern = [Enemy.NORMAL, Enemy.SCORPION, Enemy.SLIME]
        return pattern[(spawned + self.wave) % len(pattern)]

    def trigger_emp(self, enemy: Enemy) -> None:
        disabled_any = False
        disabled_targets = []
        for building in self.buildings:
            if distance(enemy.pos, building.pos) <= enemy.emp_radius:
                building.disable(enemy.emp_disable_time)
                disabled_targets.append(building)
                disabled_any = True
        self.emp_pulses.append(EmpPulse(enemy.pos.copy(), enemy.emp_radius))
        if disabled_any:
            self.add_message("Поле вимкнуло споруди!", enemy.pos.copy(), CYAN)
            self.launch_repair_drones(disabled_targets)

    def launch_repair_drones(self, targets: list) -> None:
        active_yards = [yard for yard in self.repair_yards if yard.can_launch()]
        if not active_yards:
            return
        for index, target in enumerate(targets):
            if not target.disabled:
                continue
            yard = min(active_yards, key=lambda candidate: distance(candidate.pos, target.pos))
            self.repair_drones.append(yard.launch_repair_drone(target))
            if index == 0:
                self.add_message("Ремонтні дрони вилетіли", yard.pos + pygame.Vector2(0, -32), GREEN)

    def is_repair_yard_unlocked(self) -> bool:
        return self.wave > 10

    def enemies_for_wave(self, wave: int) -> int:
        if self.is_boss_wave(wave):
            return 6 + wave // 4
        return 10 + wave * 4 + max(0, wave - 6) * 2

    def is_boss_wave(self, wave: int) -> bool:
        return wave % 5 == 0

    def draw(self) -> None:
        self.draw_world()
        mouse = pygame.mouse.get_pos()
        if self.build_area.collidepoint(mouse) and not self.game_over:
            self.draw_build_preview(mouse)
        for building in self.buildings:
            building.draw(self.screen)
        for site in self.construction_sites:
            site.draw(self.screen)
        for drone in self.builder_drones:
            drone.draw(self.screen)
        for drone in self.repair_drones:
            drone.draw(self.screen)
        for enemy in self.enemies:
            enemy.draw(self.screen)
        for bullet in self.bullets:
            bullet.draw(self.screen)
        for beam in self.beams:
            beam.draw(self.screen)
        for pulse in self.emp_pulses:
            pulse.draw(self.screen)
        for message in self.messages:
            message.draw(self.screen, self.small_font)
        self.draw_panel()
        self.draw_overlay()
        pygame.display.flip()

    def draw_world(self) -> None:
        self.screen.fill(MARS)
        for y in range(0, HEIGHT, 6):
            blend = y / HEIGHT
            color = (
                int(MARS_LIGHT[0] * (1 - blend) + MARS_SHADOW[0] * blend),
                int(MARS_LIGHT[1] * (1 - blend) + MARS_SHADOW[1] * blend),
                int(MARS_LIGHT[2] * (1 - blend) + MARS_SHADOW[2] * blend),
            )
            pygame.draw.line(self.screen, color, (0, y), (900, y), 6)

        for x in range(-80, 930, 55):
            color = DARK_MARS if (x // 55) % 2 == 0 else MARS_DUST
            pygame.draw.line(self.screen, color, (x, 0), (x - 120, HEIGHT), 2)

        for x, y in self.dust_specks:
            pygame.draw.circle(self.screen, (217, 132, 83), (x, y), 2)
            pygame.draw.circle(self.screen, (113, 58, 45), (x + 4, y + 2), 1)

        for x, y, radius in self.craters:
            pygame.draw.circle(self.screen, MARS_SHADOW, (x, y), radius)
            pygame.draw.circle(self.screen, (91, 48, 43), (x + radius // 5, y + radius // 5), int(radius * 0.75), 2)
            pygame.draw.circle(self.screen, MARS_DUST, (x - radius // 4, y - radius // 4), radius // 2)

        for x, y, width, height in self.rocks:
            points = [
                (x - width, y + height),
                (x - width // 2, y - height),
                (x + width // 3, y - height // 2),
                (x + width, y + height),
            ]
            pygame.draw.polygon(self.screen, MARS_SHADOW, points)
            pygame.draw.line(self.screen, MARS_LIGHT, points[1], points[2], 3)

        pygame.draw.lines(self.screen, PATH_EDGE, False, self.path, 58)
        pygame.draw.lines(self.screen, (64, 42, 40), False, self.path, 52)
        pygame.draw.lines(self.screen, PATH, False, self.path, 46)
        for point in self.path:
            pygame.draw.circle(self.screen, PATH, point, 23)
            pygame.draw.circle(self.screen, (229, 158, 100), point, 15, 2)

        pygame.draw.ellipse(self.screen, (45, 28, 29), pygame.Rect(824, 362, 160, 22))
        pygame.draw.rect(self.screen, (54, 61, 72), self.base_rect.inflate(16, 18), border_radius=12)
        pygame.draw.rect(self.screen, (85, 96, 110), self.base_rect, border_radius=10)
        pygame.draw.rect(self.screen, (190, 207, 216), self.base_rect.inflate(-18, -18), border_radius=8)
        pygame.draw.rect(self.screen, (58, 70, 84), pygame.Rect(869, 247, 82, 18), border_radius=5)
        pygame.draw.circle(self.screen, CYAN, self.base_rect.center, 34)
        pygame.draw.circle(self.screen, (191, 246, 255), self.base_rect.center, 20)
        for offset in (-38, 38):
            tower = pygame.Vector2(self.base_rect.center) + pygame.Vector2(offset, 54)
            pygame.draw.circle(self.screen, (62, 70, 82), tower, 15)
            pygame.draw.circle(self.screen, YELLOW, tower, 6)

        pygame.draw.rect(self.screen, PANEL, self.panel_rect)
        pygame.draw.rect(self.screen, (35, 42, 54), pygame.Rect(912, 12, 170, 696), border_radius=8)
        pygame.draw.line(self.screen, PANEL_LINE, (900, 0), (900, HEIGHT), 3)

    def draw_build_preview(self, pos: tuple[int, int]) -> None:
        point = pygame.Vector2(pos)
        building_class = self.selected_class
        allowed = (
            self.money >= building_class.COST
            and (building_class is not RepairDroneYard or self.is_repair_yard_unlocked())
            and not self.is_on_path(point)
            and not any(distance(point, building.pos) < 60 for building in self.occupied_objects)
        )
        if building_class.RANGE:
            color = (*building_class.COLOR, 44) if allowed else (226, 82, 74, 55)
            preview = pygame.Surface((building_class.RANGE * 2, building_class.RANGE * 2), pygame.SRCALPHA)
            pygame.draw.circle(preview, color, (building_class.RANGE, building_class.RANGE), building_class.RANGE)
            self.screen.blit(preview, point - pygame.Vector2(building_class.RANGE, building_class.RANGE))
        pygame.draw.circle(self.screen, (20, 24, 30), pos, 23)
        pygame.draw.circle(self.screen, building_class.COLOR if allowed else RED, pos, 19, 3)
        pygame.draw.circle(self.screen, building_class.COLOR if allowed else RED, pos, 8)

    def draw_panel(self) -> None:
        title = self.big_font.render("Оборона Марса", True, WHITE)
        self.screen.blit(title, (925, 24))
        subtitle = self.small_font.render("Аркадний режим", True, MUTED)
        self.screen.blit(subtitle, (925, 62))

        stats = [
            ("Хвиля", f"{self.wave}" + ("  БОС" if self.is_boss_wave(self.wave) else ""), RED if self.is_boss_wave(self.wave) else WHITE),
            ("Броня бази", f"{max(0, self.base_hp)} / {MAX_BASE_HP}", GREEN if self.base_hp > 8 else RED),
            ("Кристали", str(self.money), YELLOW),
            ("Рахунок", str(self.score), WHITE),
            ("Вороги", str(len(self.enemies) + self.spawn_left), WHITE),
        ]
        y = 98
        for label, value, color in stats:
            self.draw_stat(label, value, y, color)
            y += 50

        self.draw_building_option("1", "Гармата", CannonTower.COST, "cannon", 352, CYAN)
        self.draw_building_option("2", "Генератор", Generator.COST, "generator", 402, GREEN)
        self.draw_building_option("3", "Рейлган", Railgun.COST, "railgun", 452, PURPLE)
        self.draw_building_option(
            "4",
            "Ремдрони",
            RepairDroneYard.COST,
            "repair_yard",
            502,
            ORANGE,
            self.is_repair_yard_unlocked(),
        )

        repair_enabled = self.base_hp < MAX_BASE_HP and self.money >= BASE_REPAIR_COST
        self.draw_button_like(f"H: ремонт {BASE_REPAIR_COST}", 925, 548, GREEN if repair_enabled else MUTED)
        self.draw_button_like("R: перезапуск", 925, 584, GREEN)
        self.draw_button_like("Esc: вихід", 925, 630, RED)

        hint = self.small_font.render("ЛКМ: будувати", True, YELLOW)
        self.screen.blit(hint, (925, 676))

    def draw_building_option(
        self,
        key: str,
        name: str,
        cost: int,
        building_id: str,
        y: int,
        color: tuple[int, int, int],
        enabled: bool = True,
    ) -> None:
        rect = pygame.Rect(925, y, 145, 40)
        selected = self.selected_building == building_id
        border_color = color if selected and enabled else PANEL_LINE
        icon_color = color if enabled else MUTED
        pygame.draw.rect(self.screen, (24, 29, 38), rect.move(2, 3), border_radius=6)
        pygame.draw.rect(self.screen, (39, 47, 60), rect, border_radius=6)
        pygame.draw.rect(self.screen, border_color, rect, 2, border_radius=6)
        pygame.draw.circle(self.screen, icon_color, (rect.x + 17, rect.y + 20), 9)
        key_image = self.small_font.render(key, True, PANEL)
        self.screen.blit(key_image, key_image.get_rect(center=(rect.x + 17, rect.y + 20)))
        label = self.small_font.render(name, True, WHITE if enabled else MUTED)
        price_text = str(cost) if enabled else "з 11 хв."
        price = self.small_font.render(price_text, True, YELLOW if enabled else MUTED)
        self.screen.blit(label, (rect.x + 34, rect.y + 5))
        self.screen.blit(price, (rect.x + 34, rect.y + 21))

    def draw_stat(self, label: str, value: str, y: int, value_color: tuple[int, int, int]) -> None:
        pygame.draw.rect(self.screen, (27, 33, 43), pygame.Rect(922, y - 2, 151, 42), border_radius=6)
        label_image = self.small_font.render(label, True, MUTED)
        value_image = self.font.render(value, True, value_color)
        self.screen.blit(label_image, (925, y))
        self.screen.blit(value_image, (925, y + 19))

    def draw_button_like(self, text: str, x: int, y: int, color: tuple[int, int, int]) -> None:
        rect = pygame.Rect(x, y, 145, 34)
        pygame.draw.rect(self.screen, (24, 29, 38), rect.move(2, 3), border_radius=6)
        pygame.draw.rect(self.screen, (39, 47, 60), rect, border_radius=6)
        pygame.draw.rect(self.screen, color, rect, 2, border_radius=6)
        image = self.small_font.render(text, True, WHITE)
        self.screen.blit(image, image.get_rect(center=rect.center))

    def draw_overlay(self) -> None:
        if not self.game_over:
            return
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))
        title = self.big_font.render("Базу втрачено", True, RED)
        hint_image = self.font.render("Натисни ЛКМ або R, щоб почати знову", True, WHITE)
        wave_image = self.font.render(f"Ти протримався до хвилі {self.wave}", True, YELLOW)
        self.screen.blit(title, title.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 48)))
        self.screen.blit(wave_image, wave_image.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        self.screen.blit(hint_image, hint_image.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 44)))

    def add_message(self, text: str, pos: pygame.Vector2, color: tuple[int, int, int]) -> None:
        self.messages.append(FloatingText(text, pos, color))
