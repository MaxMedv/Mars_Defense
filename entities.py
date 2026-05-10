import math
from dataclasses import dataclass

import pygame

from settings import BLACK, CYAN, DARK_MARS, GREEN, MARS_SHADOW, ORANGE, PANEL, PURPLE, RED, WHITE, YELLOW
from utils import distance


@dataclass
class FloatingText:
    text: str
    pos: pygame.Vector2
    color: tuple[int, int, int]
    ttl: float = 1.2

    def update(self, dt: float) -> None:
        self.ttl -= dt
        self.pos.y -= 28 * dt

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        alpha = max(0, min(255, int(255 * self.ttl / 1.2)))
        shadow = font.render(self.text, True, BLACK)
        shadow.set_alpha(alpha // 2)
        image = font.render(self.text, True, self.color)
        image.set_alpha(alpha)
        surface.blit(shadow, shadow.get_rect(center=self.pos + pygame.Vector2(2, 2)))
        surface.blit(image, image.get_rect(center=self.pos))


@dataclass
class LaserBeam:
    start: pygame.Vector2
    end: pygame.Vector2
    ttl: float = 0.16

    def update(self, dt: float) -> None:
        self.ttl -= dt

    def draw(self, surface: pygame.Surface) -> None:
        alpha = max(0, min(255, int(255 * self.ttl / 0.16)))
        beam_surface = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.line(beam_surface, (179, 120, 255, alpha // 3), self.start, self.end, 22)
        pygame.draw.line(beam_surface, (179, 120, 255, alpha), self.start, self.end, 10)
        pygame.draw.line(beam_surface, (255, 255, 255, alpha), self.start, self.end, 3)
        pygame.draw.circle(beam_surface, (255, 255, 255, alpha), self.start, 8)
        surface.blit(beam_surface, (0, 0))


@dataclass
class EmpPulse:
    pos: pygame.Vector2
    radius: int
    ttl: float = 0.45

    def update(self, dt: float) -> None:
        self.ttl -= dt

    def draw(self, surface: pygame.Surface) -> None:
        progress = 1 - max(0, self.ttl / 0.45)
        radius = int(self.radius * progress)
        alpha = max(0, int(150 * self.ttl / 0.45))
        pulse = pygame.Surface((self.radius * 2, self.radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(pulse, (88, 203, 226, alpha), (self.radius, self.radius), radius, 4)
        pygame.draw.circle(pulse, (255, 255, 255, alpha), (self.radius, self.radius), max(4, radius // 4), 2)
        surface.blit(pulse, self.pos - pygame.Vector2(self.radius, self.radius))


class ConstructionSite:
    def __init__(self, pos: tuple[int, int], building_class: type, build_time: float) -> None:
        self.pos = pygame.Vector2(pos)
        self.building_class = building_class
        self.build_time = build_time
        self.remaining = build_time
        self.radius = 30

    @property
    def done(self) -> bool:
        return self.remaining <= 0

    @property
    def progress(self) -> float:
        return 1 - max(0, self.remaining / self.build_time)

    def update(self, dt: float) -> None:
        self.remaining -= dt

    def create_building(self):
        return self.building_class((int(self.pos.x), int(self.pos.y)))

    def draw(self, surface: pygame.Surface) -> None:
        draw_shadow(surface, self.pos, 27)
        pygame.draw.circle(surface, (40, 42, 46), self.pos, 24)
        pygame.draw.circle(surface, self.building_class.COLOR, self.pos, 21, 3)
        pygame.draw.circle(surface, (92, 72, 54), self.pos, 13)
        pygame.draw.line(surface, YELLOW, self.pos + pygame.Vector2(-14, -12), self.pos + pygame.Vector2(14, 12), 3)
        pygame.draw.line(surface, YELLOW, self.pos + pygame.Vector2(14, -12), self.pos + pygame.Vector2(-14, 12), 3)
        pygame.draw.arc(
            surface,
            WHITE,
            pygame.Rect(self.pos.x - 28, self.pos.y - 28, 56, 56),
            -math.pi / 2,
            -math.pi / 2 + math.tau * self.progress,
            4,
        )


class BuilderDrone:
    def __init__(self, start: tuple[int, int], site: ConstructionSite, offset_angle: float) -> None:
        self.pos = pygame.Vector2(start)
        self.site = site
        self.offset_angle = offset_angle
        self.speed = 255

    @property
    def done(self) -> bool:
        return self.site.done

    def update(self, dt: float) -> None:
        orbit_angle = self.offset_angle + pygame.time.get_ticks() / 320
        orbit = pygame.Vector2(math.cos(orbit_angle), math.sin(orbit_angle)) * 31
        target = self.site.pos + orbit
        direction = target - self.pos
        length = direction.length()
        step = self.speed * dt
        if length <= step:
            self.pos = target
        elif length:
            self.pos += direction.normalize() * step

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.line(surface, (255, 227, 137), self.pos, self.site.pos, 1)
        pygame.draw.circle(surface, (46, 55, 68), self.pos, 8)
        pygame.draw.circle(surface, CYAN, self.pos, 5)
        pygame.draw.circle(surface, WHITE, self.pos + pygame.Vector2(-2, -2), 2)


class RepairDrone:
    def __init__(self, start: pygame.Vector2, target) -> None:
        self.pos = start.copy()
        self.target = target
        self.speed = 420
        self.done = False

    def update(self, dt: float) -> None:
        if self.done or not self.target.disabled:
            self.done = True
            return
        direction = self.target.pos - self.pos
        length = direction.length()
        step = self.speed * dt
        if length <= step:
            self.pos = self.target.pos.copy()
            self.target.repair()
            self.done = True
        elif length:
            self.pos += direction.normalize() * step

    def draw(self, surface: pygame.Surface) -> None:
        if self.done:
            return
        pygame.draw.line(surface, GREEN, self.pos, self.target.pos, 1)
        pygame.draw.circle(surface, (38, 58, 48), self.pos, 8)
        pygame.draw.circle(surface, GREEN, self.pos, 5)
        pygame.draw.line(surface, WHITE, self.pos + pygame.Vector2(-4, 0), self.pos + pygame.Vector2(4, 0), 2)
        pygame.draw.line(surface, WHITE, self.pos + pygame.Vector2(0, -4), self.pos + pygame.Vector2(0, 4), 2)


class Enemy:
    NORMAL = "normal"
    SCORPION = "scorpion"
    ROBOT = "robot"
    SLIME = "slime"

    def __init__(
        self,
        path: list[tuple[int, int]],
        wave: int,
        is_boss: bool = False,
        enemy_type: str = NORMAL,
        segment: int = 0,
        pos: pygame.Vector2 | None = None,
        split_size: int = 1,
    ) -> None:
        self.path = [pygame.Vector2(p) for p in path]
        self.pos = pos.copy() if pos else self.path[segment].copy()
        self.segment = segment
        self.wave = wave
        self.is_boss = is_boss
        self.enemy_type = enemy_type
        self.split_size = split_size
        self.emp_timer = max(1.35, 2.8 - wave * 0.07)
        self.emp_radius = min(190, 120 + wave * 4)
        self.emp_disable_time = min(5.4, 2.8 + wave * 0.1)
        self.emp_ready = False
        self.reached_base = False

        base_hp = 72 + wave * 22 + max(0, wave - 5) * 15
        self.max_hp = base_hp
        self.speed = 62 + wave * 4.8
        self.reward = 13 + wave
        self.radius = 15
        self.base_damage = 1

        if enemy_type == self.SCORPION:
            self.max_hp = int(base_hp * 0.52)
            self.speed = int(self.speed * 2.05)
            self.reward = 11 + wave
            self.radius = 13
        elif enemy_type == self.ROBOT:
            self.max_hp = int(base_hp * 1.85)
            self.speed = max(40, int(self.speed * 0.8))
            self.reward = 20 + wave * 2
            self.radius = 18
            self.base_damage = 2
        elif enemy_type == self.SLIME:
            self.max_hp = int(base_hp * (1.18 if split_size == 1 else 0.32))
            self.speed = int(self.speed * (0.88 if split_size == 1 else 1.38))
            self.reward = 16 + wave if split_size == 1 else 4 + wave // 2
            self.radius = 18 if split_size == 1 else 11

        if is_boss:
            self.max_hp = int(self.max_hp * (7.4 + wave * 0.1))
            self.speed = max(48, self.speed - 14)
            self.reward *= 5
            self.radius = 30
            self.base_damage = 6 + wave // 8

        self.hp = self.max_hp

    @property
    def alive(self) -> bool:
        return self.hp > 0 and not self.reached_base

    @property
    def progress_score(self) -> float:
        return self.segment + self.pos.x / 10000

    @property
    def can_split(self) -> bool:
        return self.enemy_type == self.SLIME and self.split_size == 1 and not self.is_boss

    def update(self, dt: float) -> None:
        self.emp_ready = False
        if self.enemy_type == self.ROBOT and self.alive:
            self.emp_timer -= dt
            if self.emp_timer <= 0:
                self.emp_timer = max(2.5, 4.4 - self.wave * 0.06)
                self.emp_ready = True

        if self.segment >= len(self.path) - 1:
            self.reached_base = True
            return

        target = self.path[self.segment + 1]
        direction = target - self.pos
        remaining = direction.length()
        step = self.speed * dt

        if remaining <= step:
            self.pos = target.copy()
            self.segment += 1
            if self.segment >= len(self.path) - 1:
                self.reached_base = True
        elif remaining:
            self.pos += direction.normalize() * step

    def split(self) -> list["Enemy"]:
        if not self.can_split:
            return []
        children = []
        for offset in (-13, 13):
            child = Enemy(
                [(int(point.x), int(point.y)) for point in self.path],
                wave=self.wave,
                enemy_type=self.SLIME,
                segment=self.segment,
                pos=self.pos + pygame.Vector2(0, offset),
                split_size=2,
            )
            child.hp = child.max_hp
            children.append(child)
        return children

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.ellipse(
            surface,
            (45, 28, 29),
            pygame.Rect(self.pos.x - self.radius - 8, self.pos.y + self.radius - 4, self.radius * 2 + 16, 12),
        )

        if self.is_boss:
            self.draw_boss_spikes(surface)

        if self.enemy_type == self.SCORPION:
            self.draw_scorpion(surface)
        elif self.enemy_type == self.ROBOT:
            self.draw_robot(surface)
        elif self.enemy_type == self.SLIME:
            self.draw_slime(surface)
        else:
            self.draw_alien(surface)

        self.draw_hp(surface)

    def draw_alien(self, surface: pygame.Surface) -> None:
        body = ORANGE if self.is_boss else (72, 205, 94)
        outline = RED if self.is_boss else (31, 95, 48)
        pygame.draw.circle(surface, body, self.pos, self.radius)
        pygame.draw.circle(surface, (255, 188, 92) if self.is_boss else (134, 242, 149), self.pos - pygame.Vector2(8, 9), self.radius // 3)
        pygame.draw.circle(surface, outline, self.pos, self.radius, 4 if self.is_boss else 3)
        self.draw_face(surface, 9 if self.is_boss else 5)

    def draw_scorpion(self, surface: pygame.Surface) -> None:
        pygame.draw.ellipse(surface, (129, 214, 82), pygame.Rect(self.pos.x - 18, self.pos.y - 10, 36, 20))
        pygame.draw.circle(surface, (78, 150, 52), self.pos + pygame.Vector2(12, 0), 10)
        for side in (-1, 1):
            for step in (-11, 0, 11):
                start = self.pos + pygame.Vector2(step, side * 5)
                end = start + pygame.Vector2(-9, side * 12)
                pygame.draw.line(surface, (44, 91, 39), start, end, 3)
        tail_mid = self.pos + pygame.Vector2(-16, -18)
        pygame.draw.line(surface, (44, 91, 39), self.pos + pygame.Vector2(-12, -3), tail_mid, 4)
        pygame.draw.circle(surface, RED, tail_mid + pygame.Vector2(0, -5), 5)
        pygame.draw.circle(surface, BLACK, self.pos + pygame.Vector2(14, -3), 3)

    def draw_robot(self, surface: pygame.Surface) -> None:
        rect = pygame.Rect(self.pos.x - 17, self.pos.y - 17, 34, 34)
        pygame.draw.rect(surface, (97, 111, 126), rect, border_radius=6)
        pygame.draw.rect(surface, (40, 50, 63), rect, 3, border_radius=6)
        pygame.draw.rect(surface, CYAN, pygame.Rect(self.pos.x - 10, self.pos.y - 5, 20, 7), border_radius=3)
        pygame.draw.circle(surface, YELLOW, self.pos + pygame.Vector2(0, 9), 5)
        if self.emp_timer < 1.0:
            pygame.draw.circle(surface, CYAN, self.pos, int(22 + (1 - self.emp_timer) * 9), 2)

    def draw_slime(self, surface: pygame.Surface) -> None:
        color = (75, 221, 162) if self.split_size == 1 else (102, 235, 183)
        pygame.draw.circle(surface, color, self.pos, self.radius)
        pygame.draw.circle(surface, (34, 132, 96), self.pos, self.radius, 3)
        pygame.draw.circle(surface, (180, 255, 224), self.pos - pygame.Vector2(5, 6), max(3, self.radius // 3))
        pygame.draw.circle(surface, BLACK, self.pos + pygame.Vector2(-5, -1), 3)
        pygame.draw.circle(surface, BLACK, self.pos + pygame.Vector2(5, -1), 3)

    def draw_boss_spikes(self, surface: pygame.Surface) -> None:
        for angle in (210, 250, 290, 330):
            direction = pygame.Vector2(math.cos(math.radians(angle)), math.sin(math.radians(angle)))
            pygame.draw.line(surface, RED, self.pos + direction * 18, self.pos + direction * 35, 5)

    def draw_face(self, surface: pygame.Surface, eye_offset: int) -> None:
        pygame.draw.circle(surface, BLACK, self.pos + pygame.Vector2(-eye_offset, -5), 5)
        pygame.draw.circle(surface, BLACK, self.pos + pygame.Vector2(eye_offset, -5), 5)
        pygame.draw.circle(surface, RED if self.is_boss else WHITE, self.pos + pygame.Vector2(-eye_offset + 1, -6), 2)
        pygame.draw.circle(surface, RED if self.is_boss else WHITE, self.pos + pygame.Vector2(eye_offset + 1, -6), 2)
        pygame.draw.arc(
            surface,
            BLACK,
            pygame.Rect(self.pos.x - 10, self.pos.y - 2, 20, 14),
            math.radians(205),
            math.radians(335),
            3,
        )

    def draw_hp(self, surface: pygame.Surface) -> None:
        bar = pygame.Rect(self.pos.x - self.radius - 8, self.pos.y - self.radius - 13, self.radius * 2 + 16, 6)
        pygame.draw.rect(surface, DARK_MARS, bar, border_radius=3)
        pygame.draw.rect(
            surface,
            YELLOW if self.is_boss else GREEN,
            (bar.x, bar.y, int(bar.w * max(0, self.hp / self.max_hp)), bar.h),
            border_radius=3,
        )


class Bullet:
    def __init__(self, start: pygame.Vector2, target: Enemy, damage: int) -> None:
        self.pos = start.copy()
        self.target = target
        self.damage = damage
        self.speed = 440
        self.done = False

    def update(self, dt: float) -> None:
        if not self.target.alive:
            self.done = True
            return
        direction = self.target.pos - self.pos
        length = direction.length()
        step = self.speed * dt
        if length <= step:
            self.target.hp -= self.damage
            self.done = True
        elif length:
            self.pos += direction.normalize() * step

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.circle(surface, (255, 227, 137), self.pos, 8)
        pygame.draw.circle(surface, YELLOW, self.pos, 5)
        pygame.draw.circle(surface, WHITE, self.pos, 2)


class CannonTower:
    NAME = "Гармата"
    COST = 90
    RANGE = 185
    DAMAGE = 24
    FIRE_DELAY = 0.72
    COLOR = CYAN

    def __init__(self, pos: tuple[int, int]) -> None:
        self.pos = pygame.Vector2(pos)
        self.cooldown = 0.0
        self.disabled_timer = 0.0
        self.angle = -math.pi / 2
        self.radius = 29

    @property
    def disabled(self) -> bool:
        return self.disabled_timer > 0

    def disable(self, duration: float) -> None:
        self.disabled_timer = max(self.disabled_timer, duration)

    def repair(self) -> None:
        self.disabled_timer = 0

    def update(self, dt: float, enemies: list[Enemy], bullets: list[Bullet], beams: list[LaserBeam]) -> None:
        self.disabled_timer = max(0, self.disabled_timer - dt)
        self.cooldown = max(0, self.cooldown - dt)
        if self.disabled:
            return
        target = self.find_target(enemies)
        if target:
            direction = target.pos - self.pos
            self.angle = math.atan2(direction.y, direction.x)
            if self.cooldown <= 0:
                bullets.append(Bullet(self.pos, target, self.DAMAGE))
                self.cooldown = self.FIRE_DELAY

    def find_target(self, enemies: list[Enemy]) -> Enemy | None:
        candidates = [enemy for enemy in enemies if enemy.alive and distance(self.pos, enemy.pos) <= self.RANGE]
        if not candidates:
            return None
        return max(candidates, key=lambda enemy: enemy.progress_score)

    def draw(self, surface: pygame.Surface, show_range: bool = False) -> None:
        draw_range(surface, self.pos, self.RANGE, show_range, (88, 203, 226, 32))
        draw_shadow(surface, self.pos, 26)
        pygame.draw.rect(surface, MARS_SHADOW, pygame.Rect(self.pos.x - 18, self.pos.y + 10, 36, 12), border_radius=4)
        pygame.draw.circle(surface, (63, 78, 96), self.pos, 22)
        pygame.draw.circle(surface, (96, 114, 132), self.pos - pygame.Vector2(5, 6), 9)
        pygame.draw.circle(surface, CYAN if not self.disabled else (74, 88, 106), self.pos, 15)
        barrel_end = self.pos + pygame.Vector2(math.cos(self.angle), math.sin(self.angle)) * 30
        pygame.draw.line(surface, (35, 45, 60), self.pos, barrel_end, 11)
        pygame.draw.line(surface, WHITE if not self.disabled else RED, self.pos, barrel_end, 5)
        pygame.draw.circle(surface, PANEL, self.pos, 6)
        draw_disabled_icon(surface, self.pos, self.disabled)


class Railgun:
    NAME = "Рейлган"
    COST = 210
    RANGE = 330
    DAMAGE = 85
    FIRE_DELAY = 4.8
    COLOR = PURPLE

    def __init__(self, pos: tuple[int, int]) -> None:
        self.pos = pygame.Vector2(pos)
        self.cooldown = 1.0
        self.disabled_timer = 0.0
        self.angle = -math.pi / 2
        self.radius = 32

    @property
    def disabled(self) -> bool:
        return self.disabled_timer > 0

    def disable(self, duration: float) -> None:
        self.disabled_timer = max(self.disabled_timer, duration)

    def repair(self) -> None:
        self.disabled_timer = 0

    def update(self, dt: float, enemies: list[Enemy], bullets: list[Bullet], beams: list[LaserBeam]) -> None:
        self.disabled_timer = max(0, self.disabled_timer - dt)
        self.cooldown = max(0, self.cooldown - dt)
        if self.disabled:
            return
        target = self.find_target(enemies)
        if not target:
            return
        direction = target.pos - self.pos
        self.angle = math.atan2(direction.y, direction.x)
        if self.cooldown > 0:
            return

        beam_dir = direction.normalize()
        end = self.pos + beam_dir * self.RANGE
        for enemy in enemies:
            if enemy.alive and self.enemy_on_beam(enemy, beam_dir):
                enemy.hp -= self.DAMAGE
        beams.append(LaserBeam(self.pos.copy(), end))
        self.cooldown = self.FIRE_DELAY

    def find_target(self, enemies: list[Enemy]) -> Enemy | None:
        candidates = [enemy for enemy in enemies if enemy.alive and distance(self.pos, enemy.pos) <= self.RANGE]
        if not candidates:
            return None
        return max(candidates, key=lambda enemy: enemy.progress_score)

    def enemy_on_beam(self, enemy: Enemy, beam_dir: pygame.Vector2) -> bool:
        to_enemy = enemy.pos - self.pos
        projection = to_enemy.dot(beam_dir)
        if projection < 0 or projection > self.RANGE:
            return False
        closest = self.pos + beam_dir * projection
        return distance(enemy.pos, closest) <= enemy.radius + 13

    def draw(self, surface: pygame.Surface, show_range: bool = False) -> None:
        draw_range(surface, self.pos, self.RANGE, show_range, (179, 120, 255, 28))
        draw_shadow(surface, self.pos, 30)
        charge = 1 - min(1, self.cooldown / self.FIRE_DELAY)
        pygame.draw.circle(surface, (33, 29, 51), self.pos, 27)
        pygame.draw.circle(surface, (52, 47, 76), self.pos, 24)
        pygame.draw.circle(surface, PURPLE if not self.disabled else (74, 88, 106), self.pos, 16)
        pygame.draw.arc(
            surface,
            WHITE if not self.disabled else RED,
            pygame.Rect(self.pos.x - 28, self.pos.y - 28, 56, 56),
            -math.pi / 2,
            -math.pi / 2 + math.tau * charge,
            3,
        )
        barrel_end = self.pos + pygame.Vector2(math.cos(self.angle), math.sin(self.angle)) * 38
        pygame.draw.line(surface, (24, 20, 40), self.pos, barrel_end, 15)
        pygame.draw.line(surface, WHITE if not self.disabled else RED, self.pos, barrel_end, 6)
        pygame.draw.circle(surface, PANEL, self.pos, 7)
        draw_disabled_icon(surface, self.pos, self.disabled)


class Generator:
    NAME = "Генератор"
    COST = 155
    RANGE = 0
    INCOME = 8
    INCOME_DELAY = 5.2
    COLOR = GREEN

    def __init__(self, pos: tuple[int, int]) -> None:
        self.pos = pygame.Vector2(pos)
        self.timer = self.INCOME_DELAY
        self.disabled_timer = 0.0
        self.radius = 30

    @property
    def disabled(self) -> bool:
        return self.disabled_timer > 0

    def disable(self, duration: float) -> None:
        self.disabled_timer = max(self.disabled_timer, duration)

    def repair(self) -> None:
        self.disabled_timer = 0

    def update(self, dt: float) -> int:
        self.disabled_timer = max(0, self.disabled_timer - dt)
        if self.disabled:
            return 0
        self.timer -= dt
        if self.timer <= 0:
            self.timer += self.INCOME_DELAY
            return self.INCOME
        return 0

    def draw(self, surface: pygame.Surface, show_range: bool = False) -> None:
        draw_shadow(surface, self.pos, 26)
        pulse = 1 - min(1, self.timer / self.INCOME_DELAY)
        pygame.draw.circle(surface, (35, 56, 42), self.pos, 25)
        pygame.draw.circle(surface, (45, 79, 56), self.pos, 23)
        pygame.draw.circle(surface, GREEN if not self.disabled else (74, 88, 106), self.pos, 16)
        if not self.disabled:
            pygame.draw.circle(surface, (162, 255, 172), self.pos, int(8 + pulse * 7), 2)
        pygame.draw.polygon(
            surface,
            YELLOW if not self.disabled else RED,
            [
                self.pos + pygame.Vector2(-4, -13),
                self.pos + pygame.Vector2(9, -2),
                self.pos + pygame.Vector2(1, 0),
                self.pos + pygame.Vector2(6, 13),
                self.pos + pygame.Vector2(-9, 1),
                self.pos + pygame.Vector2(-1, -1),
            ],
        )
        draw_disabled_icon(surface, self.pos, self.disabled)


class RepairDroneYard:
    NAME = "Полігон дронів"
    COST = 240
    RANGE = 0
    COLOR = ORANGE

    def __init__(self, pos: tuple[int, int]) -> None:
        self.pos = pygame.Vector2(pos)
        self.disabled_timer = 0.0
        self.radius = 31

    @property
    def disabled(self) -> bool:
        return self.disabled_timer > 0

    def disable(self, duration: float) -> None:
        self.disabled_timer = max(self.disabled_timer, duration)

    def repair(self) -> None:
        self.disabled_timer = 0

    def can_launch(self) -> bool:
        return not self.disabled

    def launch_repair_drone(self, target) -> RepairDrone:
        return RepairDrone(self.pos, target)

    def update(self, dt: float) -> None:
        self.disabled_timer = max(0, self.disabled_timer - dt)

    def draw(self, surface: pygame.Surface, show_range: bool = False) -> None:
        draw_shadow(surface, self.pos, 28)
        pygame.draw.circle(surface, (75, 54, 39), self.pos, 25)
        pygame.draw.circle(surface, ORANGE if not self.disabled else (74, 88, 106), self.pos, 18)
        pygame.draw.rect(surface, (36, 44, 54), pygame.Rect(self.pos.x - 15, self.pos.y - 7, 30, 14), border_radius=4)
        pygame.draw.circle(surface, GREEN if not self.disabled else RED, self.pos + pygame.Vector2(-7, 0), 4)
        pygame.draw.circle(surface, GREEN if not self.disabled else RED, self.pos + pygame.Vector2(7, 0), 4)
        pygame.draw.arc(surface, WHITE, pygame.Rect(self.pos.x - 23, self.pos.y - 23, 46, 46), 0, math.pi, 3)
        draw_disabled_icon(surface, self.pos, self.disabled)


def draw_range(
    surface: pygame.Surface,
    pos: pygame.Vector2,
    radius: int,
    show_range: bool,
    color: tuple[int, int, int, int],
) -> None:
    if not show_range:
        return
    range_surface = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(range_surface, color, (radius, radius), radius)
    pygame.draw.circle(range_surface, color[:3] + (min(180, color[3] * 3),), (radius, radius), radius, 2)
    surface.blit(range_surface, pos - pygame.Vector2(radius, radius))


def draw_shadow(surface: pygame.Surface, pos: pygame.Vector2, radius: int) -> None:
    pygame.draw.ellipse(
        surface,
        (44, 28, 29),
        pygame.Rect(pos.x - radius, pos.y + radius * 0.45, radius * 2, radius * 0.55),
    )


def draw_disabled_icon(surface: pygame.Surface, pos: pygame.Vector2, disabled: bool) -> None:
    if not disabled:
        return
    pygame.draw.circle(surface, RED, pos + pygame.Vector2(16, -16), 8)
    pygame.draw.line(surface, WHITE, pos + pygame.Vector2(12, -20), pos + pygame.Vector2(20, -12), 2)
    pygame.draw.line(surface, WHITE, pos + pygame.Vector2(20, -20), pos + pygame.Vector2(12, -12), 2)
