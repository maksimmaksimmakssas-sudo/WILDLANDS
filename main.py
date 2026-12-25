"""WILDLANDS: Последний приют — 2D survival sandbox на Python + Pygame.

Запуск:
    python -m pip install -r requirements.txt
    python wildlands.py

Управление:
    WASD — движение, Shift — бег, мышь — прицеливание/удар/сбор
    E — взаимодействие, C — крафт, B — строительство, I — инвентарь
    1-5 — выбор предмета, R — поворот постройки, F5 — сохранить, F9 — загрузить
    Esc — пауза/закрыть окно.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pygame

# ------------------------------ НАСТРОЙКИ ---------------------------------
pygame.init()
pygame.display.set_caption("WILDLANDS: Последний приют")

WIDTH, HEIGHT = 1280, 760
FPS = 60
WORLD_SIZE = 3200
TILE = 64
SAVE_FILE = Path(__file__).with_name("wildlands_save.json")
SEED = 24117

WHITE = (238, 241, 225)
INK = (27, 35, 31)
MUTED = (165, 179, 159)
PANEL = (22, 31, 29)
PANEL_2 = (31, 44, 39)
ACCENT = (215, 177, 91)
GREEN = (111, 176, 113)
RED = (206, 83, 75)
BLUE = (91, 157, 190)

screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
clock = pygame.time.Clock()
MOBILE_KEYS = set()
TOUCHES = {}


def font(size: int, bold: bool = False) -> pygame.font.Font:
    return pygame.font.SysFont("Arial", size, bold=bold)

F_SMALL = font(15)
F_MED = font(19, True)
F_BIG = font(34, True)
F_TITLE = font(58, True)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def distance(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def draw_text(surface: pygame.Surface, text: str, x: int, y: int,
              color=WHITE, use_font: pygame.font.Font = F_MED,
              anchor: str = "topleft") -> pygame.Rect:
    image = use_font.render(str(text), True, color)
    rect = image.get_rect()
    setattr(rect, anchor, (int(x), int(y)))
    surface.blit(image, rect)
    return rect


def panel(surface: pygame.Surface, rect: pygame.Rect, color=PANEL,
          border=(76, 96, 78), radius=12, alpha=242) -> None:
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(layer, (*color, alpha), layer.get_rect(), border_radius=radius)
    pygame.draw.rect(layer, (*border, 230), layer.get_rect(), 1, border_radius=radius)
    surface.blit(layer, rect.topleft)


def bar(surface: pygame.Surface, x: int, y: int, w: int, h: int,
        value: float, maximum: float, color: Tuple[int, int, int],
        background=(48, 57, 48)) -> None:
    pygame.draw.rect(surface, background, (x, y, w, h), border_radius=4)
    fill = int(w * clamp(value / max(1, maximum), 0, 1))
    if fill > 0:
        pygame.draw.rect(surface, color, (x, y, fill, h), border_radius=4)


# ------------------------------ ДАННЫЕ ------------------------------------
ITEM_NAMES = {
    "wood": "Дерево", "stone": "Камень", "fiber": "Волокно",
    "berries": "Ягоды", "raw_meat": "Сырое мясо", "cooked_meat": "Жареное мясо",
    "hide": "Шкура", "cloth": "Ткань", "metal": "Металл", "scrap": "Хлам",
    "stone_axe": "Каменный топор", "stone_pick": "Кирка", "spear": "Копьё",
    "bow": "Лук", "arrow": "Стрела", "bandage": "Бинт", "torch": "Факел", "food": "Еда",
}
ITEM_COLORS = {
    "wood": (165, 111, 65), "stone": (140, 148, 143), "fiber": (126, 171, 100),
    "berries": (191, 76, 105), "raw_meat": (177, 90, 81), "cooked_meat": (167, 112, 62),
    "hide": (151, 119, 83), "cloth": (202, 195, 164), "metal": (127, 154, 164),
    "scrap": (170, 151, 105), "stone_axe": (183, 166, 130),
    "stone_pick": (163, 173, 168), "spear": (167, 135, 85), "bow": (137, 106, 67),
    "arrow": (192, 171, 126), "bandage": (221, 218, 196), "torch": (217, 147, 67),
    "food": (191, 76, 105),
}

RECIPES = [
    ("stone_axe", "Каменный топор", {"wood": 6, "stone": 4, "fiber": 2}, "Рубит деревья быстрее"),
    ("stone_pick", "Каменная кирка", {"wood": 5, "stone": 5, "fiber": 2}, "Добывает камень и металл"),
    ("spear", "Копьё", {"wood": 8, "stone": 3, "fiber": 3}, "Оружие ближнего боя"),
    ("bow", "Лук", {"wood": 8, "fiber": 6}, "Стреляет на расстоянии"),
    ("arrow", "5 стрел", {"wood": 3, "stone": 2}, "Боеприпасы для лука"),
    ("bandage", "Бинт", {"fiber": 5, "cloth": 1}, "Восстанавливает здоровье"),
    ("torch", "Факел", {"wood": 3, "fiber": 2}, "Свет в ночи"),
]
BUILDINGS = {
    "wall": {"name": "Стена", "cost": {"wood": 12}, "size": (48, 18), "hp": 180},
    "floor": {"name": "Фундамент", "cost": {"wood": 8}, "size": (48, 48), "hp": 130},
    "campfire": {"name": "Костёр", "cost": {"wood": 6, "stone": 6}, "size": (28, 28), "hp": 80},
    "chest": {"name": "Сундук", "cost": {"wood": 16}, "size": (30, 25), "hp": 100},
    "door": {"name": "Дверь", "cost": {"wood": 14}, "size": (48, 18), "hp": 140},
}


@dataclass
class Resource:
    x: float
    y: float
    kind: str
    hp: float
    max_hp: float
    variant: int = 0


@dataclass
class Building:
    x: float
    y: float
    kind: str
    rotation: int = 0
    fuel: float = 0.0


@dataclass
class Wolf:
    x: float
    y: float
    hp: float = 65
    max_hp: float = 65
    attack_cd: float = 0.0
    wander_angle: float = 0.0
    wander_time: float = 0.0
    hit_flash: float = 0.0


@dataclass
class Arrow:
    x: float
    y: float
    vx: float
    vy: float
    life: float = 1.8


# ------------------------------ МИР ---------------------------------------
class World:
    def __init__(self) -> None:
        self.rng = random.Random(SEED)
        self.resources: List[Resource] = []
        self.buildings: List[Building] = []
        self.wolves: List[Wolf] = []
        self.arrows: List[Arrow] = []
        self.lakes = [
            (790, 710, 245, 175), (2350, 720, 260, 190),
            (1740, 2180, 230, 160), (650, 2520, 210, 145),
            (2780, 2560, 240, 175),
        ]
        self.ground = self.make_ground()
        self.generate()

    def water_at(self, x: float, y: float, margin: float = 0) -> bool:
        for lx, ly, rx, ry in self.lakes:
            if ((x-lx)/(rx+margin))**2 + ((y-ly)/(ry+margin))**2 < 1:
                return True
        return False

    def make_ground(self) -> pygame.Surface:
        surf = pygame.Surface((WORLD_SIZE, WORLD_SIZE)).convert()
        rng = random.Random(SEED + 99)
        grass = [(75, 111, 71), (79, 116, 73), (73, 107, 69), (83, 119, 75)]
        for ty in range(0, WORLD_SIZE, TILE):
            for tx in range(0, WORLD_SIZE, TILE):
                c = rng.choice(grass)
                pygame.draw.rect(surf, c, (tx, ty, TILE, TILE))
                # Небольшие пятна и травинки делают землю менее плоской.
                for _ in range(5):
                    px = tx + rng.randrange(5, TILE-5)
                    py = ty + rng.randrange(5, TILE-5)
                    shade = rng.choice([(91, 128, 79), (64, 99, 65), (101, 133, 82)])
                    pygame.draw.circle(surf, shade, (px, py), rng.randrange(2, 5))
        # Песчаные берега и вода.
        for lx, ly, rx, ry in self.lakes:
            pygame.draw.ellipse(surf, (153, 143, 96), (lx-rx-12, ly-ry-12, 2*(rx+12), 2*(ry+12)))
            pygame.draw.ellipse(surf, (57, 119, 139), (lx-rx, ly-ry, 2*rx, 2*ry))
            pygame.draw.ellipse(surf, (65, 137, 153), (lx-rx+14, ly-ry+13, 2*rx-28, 2*ry-26))
            for i in range(15):
                px = lx + rng.uniform(-rx*.65, rx*.65)
                py = ly + rng.uniform(-ry*.65, ry*.65)
                if ((px-lx)/rx)**2 + ((py-ly)/ry)**2 < .7:
                    pygame.draw.arc(surf, (94, 157, 164), (px, py, 32, 9), .1, 2.4, 2)
        # Дорожки между несколькими точками интереса.
        pygame.draw.lines(surf, (112, 105, 76), False,
                          [(120, 300), (600, 500), (1100, 1000), (1700, 1500), (2500, 1800), (3050, 2850)], 18)
        pygame.draw.lines(surf, (132, 119, 82), False,
                          [(120, 300), (600, 500), (1100, 1000), (1700, 1500), (2500, 1800), (3050, 2850)], 3)
        return surf

    def generate(self) -> None:
        rng = self.rng
        # Стартовая поляна вокруг лагеря.
        for i in range(520):
            x, y = rng.randint(55, WORLD_SIZE-55), rng.randint(55, WORLD_SIZE-55)
            if distance(x, y, 520, 520) < 190 or self.water_at(x, y, 45):
                continue
            roll = rng.random()
            if roll < .39:
                kind, hp = "tree", 100
            elif roll < .67:
                kind, hp = "rock", 90
            elif roll < .84:
                kind, hp = "bush", 35
            elif roll < .95:
                kind, hp = "iron", 130
            else:
                kind, hp = "crate", 1
            # Не ставим объекты почти вплотную друг к другу.
            if any(distance(x, y, o.x, o.y) < 44 for o in self.resources[-14:]):
                continue
            self.resources.append(Resource(x, y, kind, hp, hp, rng.randrange(4)))
        # Волки в лесных областях, подальше от точки появления.
        for _ in range(13):
            for _try in range(100):
                x, y = rng.randint(100, WORLD_SIZE-100), rng.randint(100, WORLD_SIZE-100)
                if distance(x, y, 520, 520) > 430 and not self.water_at(x, y, 45):
                    self.wolves.append(Wolf(x, y, wander_angle=rng.random()*math.tau))
                    break
        # Небольшие заброшенные руины — сундуки и металл вокруг.
        for cx, cy in [(1420, 900), (2470, 1510), (1050, 2500)]:
            for dx, dy in [(-55, -35), (55, -35), (-55, 35), (55, 35)]:
                self.resources.append(Resource(cx+dx, cy+dy, "rock", 90, 90, 1))
            self.resources.append(Resource(cx, cy, "crate", 1, 1, 0))
            for i in range(3):
                self.resources.append(Resource(cx+rng.randint(-90, 90), cy+rng.randint(-80, 80), "iron", 130, 130, i))


# ------------------------------ ИГРА --------------------------------------
class Game:
    def __init__(self) -> None:
        self.world = World()
        self.player_x, self.player_y = 520.0, 520.0
        self.player_hp = 100.0
        self.hunger = 100.0
        self.thirst = 100.0
        self.stamina = 100.0
        self.inventory: Dict[str, int] = {
            "wood": 12, "stone": 10, "fiber": 8, "berries": 4,
            "stone_axe": 1, "stone_pick": 1,
        }
        self.selected = 0
        self.hotbar = ["stone_axe", "stone_pick", "spear", "bow", "food"]
        self.day_time = 8 * 60.0
        self.day = 1
        self.elapsed = 0.0
        self.attack_cd = 0.0
        self.attack_flash = 0.0
        self.build_mode = False
        self.build_kind = "wall"
        self.build_rotation = 0
        self.menu = "title"
        self.show_craft = False
        self.show_inventory = False
        self.paused = False
        self.dead = False
        self.notice = "Добро пожаловать! Собирай ресурсы и построй укрытие."
        self.notice_timer = 5.0
        self.camera_x = self.player_x - WIDTH/2
        self.camera_y = self.player_y - HEIGHT/2
        self.auto_save_timer = 0.0
        self.kills = 0
        self.mouse_world = (self.player_x, self.player_y)
        self.last_interact = 0.0
        self.cook_progress = 0.0
        self.world_map_open = False
        self.running = True
        self.respawn_timer = 0.0
        self._mouse_down = False

    def say(self, message: str, seconds: float = 3.0) -> None:
        self.notice = message
        self.notice_timer = seconds

    def has_cost(self, cost: Dict[str, int]) -> bool:
        return all(self.inventory.get(k, 0) >= v for k, v in cost.items())

    def pay(self, cost: Dict[str, int]) -> bool:
        if not self.has_cost(cost):
            missing = [ITEM_NAMES.get(k, k) for k, v in cost.items() if self.inventory.get(k, 0) < v]
            self.say("Не хватает: " + ", ".join(missing), 2.4)
            return False
        for key, value in cost.items():
            self.inventory[key] = self.inventory.get(key, 0) - value
        return True

    def give(self, item: str, amount: int) -> None:
        self.inventory[item] = self.inventory.get(item, 0) + amount

    def active_item(self) -> str:
        item = self.hotbar[self.selected]
        if item == "food":
            if self.inventory.get("cooked_meat", 0) > 0:
                return "cooked_meat"
            if self.inventory.get("berries", 0) > 0:
                return "berries"
            return "food"
        return item

    def use_item(self) -> None:
        item = self.active_item()
        if item == "berries" and self.inventory.get("berries", 0) > 0:
            self.inventory["berries"] -= 1
            self.hunger = min(100, self.hunger + 17)
            self.thirst = min(100, self.thirst + 8)
            self.say("Ты съел ягоды. Немного утолил голод и жажду.")
        elif item == "cooked_meat" and self.inventory.get("cooked_meat", 0) > 0:
            self.inventory["cooked_meat"] -= 1
            self.hunger = min(100, self.hunger + 38)
            self.say("Вкусно. Силы возвращаются.")
        elif item == "food":
            self.say("Еды нет. Найди кусты или приготовь мясо.")
        elif item == "bandage" and self.inventory.get("bandage", 0) > 0:
            if self.player_hp >= 99:
                self.say("Здоровье уже почти полное.")
            else:
                self.inventory["bandage"] -= 1
                self.player_hp = min(100, self.player_hp + 42)
                self.say("Ты перевязал раны.")
        elif item in ("stone_axe", "stone_pick", "spear", "bow"):
            if self.inventory.get(item, 0) <= 0:
                self.say("Сначала создай этот предмет в меню крафта.")
            else:
                self.say(ITEM_NAMES[item] + " выбран.", 1.3)

    def start_game(self, fresh: bool = True) -> None:
        if fresh:
            self.__init__()
            self.menu = "game"
        else:
            self.menu = "game"
            self.paused = False

    def save(self) -> None:
        data = {
            "version": 1,
            "player": [self.player_x, self.player_y, self.player_hp, self.hunger, self.thirst, self.stamina],
            "inventory": self.inventory,
            "day_time": self.day_time, "day": self.day, "elapsed": self.elapsed,
            "kills": self.kills,
            "resources": [asdict(r) for r in self.world.resources],
            "buildings": [asdict(b) for b in self.world.buildings],
            "wolves": [asdict(w) for w in self.world.wolves],
        }
        try:
            SAVE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            self.say("Мир сохранён.", 2)
        except OSError as exc:
            self.say(f"Не удалось сохранить: {exc}", 3)

    def load(self) -> bool:
        if not SAVE_FILE.exists():
            self.say("Сохранение не найдено.")
            return False
        try:
            data = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
            p = data["player"]
            self.player_x, self.player_y = float(p[0]), float(p[1])
            self.player_hp, self.hunger, self.thirst, self.stamina = map(float, p[2:6])
            self.inventory = {str(k): int(v) for k, v in data.get("inventory", {}).items()}
            self.day_time = float(data.get("day_time", 480))
            self.day = int(data.get("day", 1))
            self.elapsed = float(data.get("elapsed", 0))
            self.kills = int(data.get("kills", 0))
            self.world.resources = [Resource(**r) for r in data.get("resources", [])]
            self.world.buildings = [Building(**b) for b in data.get("buildings", [])]
            self.world.wolves = [Wolf(**w) for w in data.get("wolves", [])]
            self.world.arrows = []
            self.menu = "game"
            self.paused = False
            self.dead = False
            self.say("Сохранение загружено. С возвращением!", 3)
            return True
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.say(f"Ошибка загрузки сохранения: {exc}", 4)
            return False

    # -------------------------- ИГРОВЫЕ ДЕЙСТВИЯ ---------------------------
    def nearest_resource(self, max_dist: float = 76) -> Optional[Resource]:
        found, best = None, max_dist
        for obj in self.world.resources:
            d = distance(self.player_x, self.player_y, obj.x, obj.y)
            if d < best:
                found, best = obj, d
        return found

    def nearest_building(self, kind: Optional[str] = None, max_dist: float = 76) -> Optional[Building]:
        found, best = None, max_dist
        for b in self.world.buildings:
            if kind and b.kind != kind:
                continue
            d = distance(self.player_x, self.player_y, b.x, b.y)
            if d < best:
                found, best = b, d
        return found

    def harvest(self, obj: Resource) -> None:
        item = self.active_item()
        power = 18.0
        if obj.kind == "tree":
            if item == "stone_axe" and self.inventory.get("stone_axe", 0) > 0:
                power = 48
            elif item == "stone_pick":
                power = 10
        elif obj.kind in ("rock", "iron"):
            if item == "stone_pick" and self.inventory.get("stone_pick", 0) > 0:
                power = 45
            elif item == "stone_axe":
                power = 10
        elif obj.kind == "bush":
            power = 25
        else:
            return
        obj.hp -= power
        self.attack_flash = .16
        if obj.hp <= 0:
            if obj.kind == "tree":
                amount = random.randint(7, 12)
                self.give("wood", amount)
                self.give("fiber", random.randint(0, 2))
                self.say(f"Дерево срублено: +{amount} дерева.")
            elif obj.kind == "rock":
                amount = random.randint(5, 9)
                self.give("stone", amount)
                self.say(f"Камень добыт: +{amount} камня.")
            elif obj.kind == "iron":
                amount = random.randint(3, 6)
                self.give("metal", amount)
                self.give("stone", random.randint(1, 3))
                self.say(f"Жила добыта: +{amount} металла.")
            elif obj.kind == "bush":
                berries = random.randint(2, 4)
                self.give("berries", berries)
                self.give("fiber", random.randint(1, 3))
                self.say(f"Собраны ягоды и волокно: +{berries} ягод.")
            self.world.resources.remove(obj)

    def attack(self) -> None:
        if self.attack_cd > 0 or self.dead:
            return
        item = self.active_item()
        mouse_x, mouse_y = self.mouse_world
        dx, dy = mouse_x-self.player_x, mouse_y-self.player_y
        length = max(1, math.hypot(dx, dy))
        dx, dy = dx/length, dy/length
        self.attack_flash = .22
        self.attack_cd = .34 if item != "bow" else .55
        if item == "bow" and self.inventory.get("bow", 0) > 0:
            if self.inventory.get("arrow", 0) <= 0:
                self.say("Нет стрел. Создай их в меню крафта.", 1.7)
                return
            self.inventory["arrow"] -= 1
            self.world.arrows.append(Arrow(self.player_x+dx*18, self.player_y+dy*18,
                                           dx*590, dy*590))
            return
        # Сначала собираем ближайший объект, если он в радиусе удара.
        obj = self.nearest_resource(72)
        if obj and distance(self.player_x, self.player_y, obj.x, obj.y) < 72:
            self.harvest(obj)
            return
        damage = 26
        reach = 63
        if item == "spear" and self.inventory.get("spear", 0) > 0:
            damage, reach = 48, 90
        elif item == "stone_axe" and self.inventory.get("stone_axe", 0) > 0:
            damage, reach = 31, 58
        for wolf in self.world.wolves:
            vx, vy = wolf.x-self.player_x, wolf.y-self.player_y
            dist = math.hypot(vx, vy)
            if dist <= reach and dist > 0 and (vx*dx + vy*dy)/dist > .15:
                wolf.hp -= damage
                wolf.hit_flash = .13
                wolf.x += dx*13
                wolf.y += dy*13
                if wolf.hp <= 0:
                    self.world.wolves.remove(wolf)
                    self.kills += 1
                    meat = random.randint(2, 3)
                    self.give("raw_meat", meat)
                    self.give("hide", 1)
                    self.say(f"Волк побеждён: +{meat} мяса, +1 шкура.")
                else:
                    self.say("Попадание! Волк ранен.", 1)
                return

    def interact(self) -> None:
        # Вода — самый быстрый способ пополнить жажду.
        for lx, ly, rx, ry in self.world.lakes:
            d = distance(self.player_x, self.player_y, lx, ly)
            edge_dist = abs(math.sqrt(((self.player_x-lx)/rx)**2 + ((self.player_y-ly)/ry)**2)-1) * min(rx, ry)
            if d < max(rx, ry)+45 and edge_dist < 55:
                self.thirst = min(100, self.thirst + 42)
                self.say("Ты напился чистой воды.")
                return
        crate = next((o for o in self.world.resources if o.kind == "crate" and distance(self.player_x, self.player_y, o.x, o.y) < 82), None)
        if crate:
            self.world.resources.remove(crate)
            loot = {"scrap": random.randint(3, 8), "metal": random.randint(1, 3),
                    "cloth": random.randint(0, 2), "berries": random.randint(0, 2)}
            for k, v in loot.items():
                self.give(k, v)
            self.say("Ящик обыскан: найден полезный хлам.", 3)
            return
        fire = self.nearest_building("campfire", 90)
        if fire:
            if self.inventory.get("raw_meat", 0) > 0:
                self.inventory["raw_meat"] -= 1
                fire.fuel += 1.0
                self.cook_progress += 1.0
                self.say("Ты положил мясо на костёр. Оно приготовится через пару секунд.", 3)
            else:
                self.say("Костёр потрескивает. Для готовки нужно сырое мясо.")
            return
        chest = self.nearest_building("chest", 80)
        if chest:
            self.say("Сундук пока декоративный. Храни ресурсы в рюкзаке.")
            return
        self.say("Рядом нечего использовать. Подойди к воде, ящику или костру.", 2)

    def craft(self, recipe_index: int) -> None:
        if not (0 <= recipe_index < len(RECIPES)):
            return
        item, name, cost, description = RECIPES[recipe_index]
        if not self.pay(cost):
            return
        amount = 5 if item == "arrow" else 1
        self.give(item, amount)
        self.say(f"Создано: {name}" + (f" x{amount}" if amount > 1 else "") + ".")

    def place_building(self, x: float, y: float) -> None:
        spec = BUILDINGS[self.build_kind]
        if not self.pay(spec["cost"]):
            return
        x = round(x / 48) * 48
        y = round(y / 48) * 48
        if distance(x, y, self.player_x, self.player_y) > 210:
            # Возвращаем ресурсы, если место слишком далеко.
            for k, v in spec["cost"].items(): self.give(k, v)
            self.say("Строить можно не дальше 210 метров от себя.")
            return
        if self.world.water_at(x, y, 22) or any(distance(x, y, r.x, r.y) < 35 for r in self.world.resources if r.kind in ("tree", "rock", "iron")):
            for k, v in spec["cost"].items(): self.give(k, v)
            self.say("Здесь нельзя строить. Выбери свободное место.")
            return
        if any(distance(x, y, b.x, b.y) < 34 for b in self.world.buildings):
            for k, v in spec["cost"].items(): self.give(k, v)
            self.say("Слишком близко к другой постройке.")
            return
        self.world.buildings.append(Building(x, y, self.build_kind, self.build_rotation))
        self.say(BUILDINGS[self.build_kind]["name"] + " построена.")

    # ------------------------------- UPDATE --------------------------------
    def update(self, dt: float) -> None:
        if self.menu != "game" or self.paused:
            return
        self.elapsed += dt
        self.attack_cd = max(0, self.attack_cd-dt)
        self.attack_flash = max(0, self.attack_flash-dt)
        self.notice_timer = max(0, self.notice_timer-dt)
        self.auto_save_timer += dt
        if self.auto_save_timer >= 75:
            self.auto_save_timer = 0
            # Автосохранение без всплывающего сообщения.
            self._quiet_save()

        # Смена времени суток: полный игровой день длится около 12 минут.
        old_day = self.day
        self.day_time += dt * 2.0
        if self.day_time >= 24*60:
            self.day_time -= 24*60
            self.day += 1
        if self.day != old_day:
            self.say(f"Наступил день {self.day}. Новый рассвет — новые опасности.", 3)

        keys = pygame.key.get_pressed()
        pressed = lambda key: bool(keys[key]) or key in MOBILE_KEYS
        dx = (pressed(pygame.K_d) or pressed(pygame.K_RIGHT)) - (pressed(pygame.K_a) or pressed(pygame.K_LEFT))
        dy = (pressed(pygame.K_s) or pressed(pygame.K_DOWN)) - (pressed(pygame.K_w) or pressed(pygame.K_UP))
        moving = bool(dx or dy)
        if moving:
            length = math.hypot(dx, dy)
            dx, dy = dx/length, dy/length
        sprint = moving and (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and self.stamina > 2
        speed = 195 if not sprint else 285
        if sprint: self.stamina = max(0, self.stamina - 24*dt)
        else: self.stamina = min(100, self.stamina + 15*dt)
        nx, ny = self.player_x + dx*speed*dt, self.player_y + dy*speed*dt
        nx = clamp(nx, 25, WORLD_SIZE-25)
        ny = clamp(ny, 25, WORLD_SIZE-25)
        if not self.world.water_at(nx, ny, -8):
            # Столкновение с деревьями/камнями и стенами.
            blocked = False
            for obj in self.world.resources:
                if obj.kind in ("tree", "rock", "iron") and distance(nx, ny, obj.x, obj.y) < (30 if obj.kind == "tree" else 26):
                    blocked = True; break
            if not blocked:
                for b in self.world.buildings:
                    if b.kind in ("wall", "door") and distance(nx, ny, b.x, b.y) < 31:
                        blocked = True; break
            if not blocked:
                self.player_x, self.player_y = nx, ny
            else:
                # Скользим вдоль препятствия.
                if not self.world.water_at(nx, self.player_y, -8): self.player_x = nx
                if not self.world.water_at(self.player_x, ny, -8): self.player_y = ny

        self.hunger = max(0, self.hunger - .34*dt)
        self.thirst = max(0, self.thirst - .52*dt)
        if self.hunger <= 0: self.player_hp = max(0, self.player_hp - 2.0*dt)
        if self.thirst <= 0: self.player_hp = max(0, self.player_hp - 3.4*dt)
        if self.hunger > 55 and self.thirst > 40 and self.player_hp < 100:
            self.player_hp = min(100, self.player_hp + .55*dt)
        if self.player_hp <= 0 and not self.dead:
            self.dead = True
            self.respawn_timer = 0
            self.say("Ты погиб. Нажми Enter, чтобы вернуться в мир.", 10)

        # Волки преследуют игрока, но могут потерять его на расстоянии.
        for wolf in list(self.world.wolves):
            wolf.attack_cd = max(0, wolf.attack_cd-dt)
            wolf.hit_flash = max(0, wolf.hit_flash-dt)
            d = distance(wolf.x, wolf.y, self.player_x, self.player_y)
            if d < 470 and not self.dead:
                vx, vy = self.player_x-wolf.x, self.player_y-wolf.y
                if d > 1:
                    wolf.x += vx/d*105*dt
                    wolf.y += vy/d*105*dt
                if d < 31 and wolf.attack_cd <= 0:
                    self.player_hp = max(0, self.player_hp-12)
                    wolf.attack_cd = 1.25
                    self.say("Волк кусает тебя! Отбивайся или убегай.", 1.5)
            else:
                wolf.wander_time -= dt
                if wolf.wander_time <= 0:
                    wolf.wander_angle = random.random()*math.tau
                    wolf.wander_time = random.uniform(1.5, 4.0)
                wolf.x += math.cos(wolf.wander_angle)*20*dt
                wolf.y += math.sin(wolf.wander_angle)*20*dt
            wolf.x = clamp(wolf.x, 25, WORLD_SIZE-25)
            wolf.y = clamp(wolf.y, 25, WORLD_SIZE-25)

        # Стрелы.
        for arrow in list(self.world.arrows):
            arrow.x += arrow.vx*dt
            arrow.y += arrow.vy*dt
            arrow.life -= dt
            hit = None
            for wolf in self.world.wolves:
                if distance(arrow.x, arrow.y, wolf.x, wolf.y) < 22:
                    hit = wolf; break
            if hit:
                hit.hp -= 52
                hit.hit_flash = .12
                if hit.hp <= 0:
                    self.world.wolves.remove(hit)
                    self.kills += 1
                    self.give("raw_meat", random.randint(2, 3)); self.give("hide", 1)
                    self.say("Волк побеждён из лука: добыча получена!")
                self.world.arrows.remove(arrow)
            elif arrow.life <= 0 or not (0 < arrow.x < WORLD_SIZE and 0 < arrow.y < WORLD_SIZE):
                self.world.arrows.remove(arrow)

        # Готовка мяса на костре.
        for fire in self.world.buildings:
            if fire.kind == "campfire" and fire.fuel > 0:
                fire.fuel -= dt
                if fire.fuel <= .01:
                    self.give("cooked_meat", 1)
                    self.say("Мясо готово! Выбери его в инвентаре и нажми E.", 3)

        # Камера с мягким следованием.
        target_x = clamp(self.player_x-WIDTH/2, 0, WORLD_SIZE-WIDTH)
        target_y = clamp(self.player_y-HEIGHT/2, 0, WORLD_SIZE-HEIGHT)
        self.camera_x += (target_x-self.camera_x)*min(1, dt*7)
        self.camera_y += (target_y-self.camera_y)*min(1, dt*7)

    def _quiet_save(self) -> None:
        # Используется для автосохранения без уведомления на экране.
        data = {
            "version": 1,
            "player": [self.player_x, self.player_y, self.player_hp, self.hunger, self.thirst, self.stamina],
            "inventory": self.inventory, "day_time": self.day_time, "day": self.day,
            "elapsed": self.elapsed, "kills": self.kills,
            "resources": [asdict(r) for r in self.world.resources],
            "buildings": [asdict(b) for b in self.world.buildings],
            "wolves": [asdict(w) for w in self.world.wolves],
        }
        try: SAVE_FILE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError: pass

    # ------------------------------- INPUT ---------------------------------
    def handle_key(self, key: int) -> None:
        if self.menu == "title":
            if key in (pygame.K_RETURN, pygame.K_SPACE): self.start_game(True)
            elif key == pygame.K_F9: self.load()
            return
        if self.menu != "game": return
        if self.dead:
            if key == pygame.K_RETURN:
                self.player_x, self.player_y = 520, 520
                self.player_hp, self.hunger, self.thirst = 70, 65, 65
                self.dead = False
                self.say("Ты вернулся в мир. Собери вещи и будь осторожнее!", 4)
            return
        if key == pygame.K_ESCAPE:
            if self.show_craft: self.show_craft = False
            elif self.show_inventory: self.show_inventory = False
            elif self.build_mode: self.build_mode = False
            else: self.paused = not self.paused
        elif self.paused:
            if key == pygame.K_RETURN: self.paused = False
            elif key == pygame.K_F5: self.save()
            return
        elif key == pygame.K_c:
            self.show_craft = not self.show_craft; self.show_inventory = False; self.build_mode = False
        elif key == pygame.K_i or key == pygame.K_TAB:
            self.show_inventory = not self.show_inventory; self.show_craft = False
        elif key == pygame.K_b:
            self.build_mode = not self.build_mode; self.show_craft = False; self.show_inventory = False
            if self.build_mode: self.say("Режим строительства: 1-5 — тип постройки, R — поворот, ЛКМ — поставить.", 4)
        elif key == pygame.K_e:
            self.interact()
        elif key == pygame.K_q:
            if self.inventory.get("bandage", 0) > 0 and self.player_hp < 99:
                self.inventory["bandage"] -= 1
                self.player_hp = min(100, self.player_hp + 42)
                self.say("Ты использовал бинт и восстановил здоровье.")
            elif self.inventory.get("bandage", 0) <= 0:
                self.say("Бинтов нет. Создай бинт в меню крафта.")
            else:
                self.say("Здоровье уже почти полное.")
        elif key == pygame.K_f5:
            self.save()
        elif key == pygame.K_f9:
            self.load()
        elif key == pygame.K_m:
            self.world_map_open = not self.world_map_open
        elif key == pygame.K_r and self.build_mode:
            self.build_rotation = (self.build_rotation+1) % 2
        elif pygame.K_1 <= key <= pygame.K_5:
            number = key-pygame.K_1
            if self.build_mode:
                self.build_kind = ["wall", "floor", "campfire", "chest", "door"][number]
            else:
                self.selected = number
        elif key == pygame.K_SPACE:
            self.use_item()

    def handle_mouse(self, pos: Tuple[int, int], button: int) -> None:
        if self.menu != "game" or self.paused or self.dead: return
        mx, my = pos
        if self.show_craft:
            # Нажатия по рецептам.
            panel_rect = pygame.Rect(WIDTH-360, 105, 340, min(520, HEIGHT-130))
            if panel_rect.collidepoint(pos):
                start_y = panel_rect.y+83
                row_h = 58
                for i in range(len(RECIPES)):
                    if pygame.Rect(panel_rect.x+14, start_y+i*row_h, 312, 52).collidepoint(pos):
                        self.craft(i); return
                return
        if self.show_inventory:
            if pygame.Rect(WIDTH-370, 110, 350, HEIGHT-140).collidepoint(pos): return
            self.show_inventory = False
        if button == 1:
            wx, wy = mx+self.camera_x, my+self.camera_y
            if self.build_mode:
                self.place_building(wx, wy)
            else:
                self.attack()

    # -------------------------------- DRAW ---------------------------------
    def draw_world(self, surface: pygame.Surface) -> None:
        camx, camy = int(self.camera_x), int(self.camera_y)
        surface.blit(self.world.ground, (-camx, -camy))
        # Декор на экране: сухие веточки и цветочки.
        rng = random.Random(901)
        # Не рисуем весь мир каждый кадр: декоративные точки привязаны к экранным тайлам.
        start_x = max(0, (camx//128)*128)
        start_y = max(0, (camy//128)*128)
        for y in range(start_y, min(WORLD_SIZE, camy+HEIGHT+128), 128):
            for x in range(start_x, min(WORLD_SIZE, camx+WIDTH+128), 128):
                n = (x*17+y*31+SEED) & 0xFFFFFFFF
                r = random.Random(n)
                for _ in range(3):
                    px, py = x+r.randrange(15, 112), y+r.randrange(15, 112)
                    if not self.world.water_at(px, py):
                        col = r.choice([(112, 139, 86), (55, 90, 61), (145, 145, 91)])
                        pygame.draw.circle(surface, col, (int(px-camx), int(py-camy)), r.randrange(1, 3))

        # Ресурсы, постройки и звери сортируются по Y для псевдо-объёма.
        drawables = []
        for r in self.world.resources:
            if camx-90 < r.x < camx+WIDTH+90 and camy-100 < r.y < camy+HEIGHT+100:
                drawables.append((r.y, "resource", r))
        for b in self.world.buildings:
            if camx-90 < b.x < camx+WIDTH+90 and camy-90 < b.y < camy+HEIGHT+90:
                drawables.append((b.y, "building", b))
        for w in self.world.wolves:
            if camx-90 < w.x < camx+WIDTH+90 and camy-90 < w.y < camy+HEIGHT+90:
                drawables.append((w.y, "wolf", w))
        drawables.append((self.player_y, "player", None))
        for _, kind, obj in sorted(drawables, key=lambda a: a[0]):
            if kind == "resource": self.draw_resource(surface, obj)
            elif kind == "building": self.draw_building(surface, obj)
            elif kind == "wolf": self.draw_wolf(surface, obj)
            else: self.draw_player(surface)
        # Стрелы поверх персонажей.
        for arrow in self.world.arrows:
            x, y = int(arrow.x-camx), int(arrow.y-camy)
            pygame.draw.line(surface, (234, 213, 160), (x-5, y+3), (x+5, y-3), 3)
            pygame.draw.circle(surface, (65, 55, 43), (x+5, y-3), 2)

    def draw_resource(self, surface: pygame.Surface, obj: Resource) -> None:
        x, y = int(obj.x-self.camera_x), int(obj.y-self.camera_y)
        if obj.kind == "tree":
            pygame.draw.ellipse(surface, (39, 68, 46), (x-24, y+13, 50, 16))
            pygame.draw.rect(surface, (104, 73, 48), (x-6, y-12, 13, 37), border_radius=4)
            leaf = [(75, 130, 71), (82, 142, 76), (68, 119, 66), (94, 146, 78)][obj.variant]
            pygame.draw.circle(surface, (46, 83, 53), (x, y-26), 28)
            pygame.draw.circle(surface, leaf, (x-2, y-30), 25)
            pygame.draw.circle(surface, tuple(min(255, c+17) for c in leaf), (x-9, y-39), 11)
            pygame.draw.circle(surface, (109, 158, 85), (x+12, y-24), 8)
        elif obj.kind in ("rock", "iron"):
            pygame.draw.ellipse(surface, (42, 63, 49), (x-23, y+10, 48, 13))
            col = (116, 126, 122) if obj.kind == "rock" else (116, 133, 132)
            pts = [(x-22,y+4),(x-17,y-13),(x-3,y-24),(x+13,y-17),(x+23,y+2),(x+15,y+12),(x-13,y+12)]
            pygame.draw.polygon(surface, (75, 85, 82), pts)
            pygame.draw.polygon(surface, col, [(x-18,y+2),(x-12,y-12),(x-2,y-20),(x+10,y-14),(x+18,y),(x+11,y+8),(x-11,y+8)])
            pygame.draw.line(surface, (179, 185, 171), (x-9,y-11), (x-1,y-17), 3)
            if obj.kind == "iron":
                pygame.draw.circle(surface, (184, 116, 77), (x+7,y-4), 4)
                pygame.draw.circle(surface, (184, 116, 77), (x-8,y+2), 3)
        elif obj.kind == "bush":
            pygame.draw.ellipse(surface, (42, 67, 45), (x-21, y+7, 42, 12))
            for ox, oy, rad in [(-10,-5,12),(3,-12,14),(12,-2,11),(-3,1,13)]:
                pygame.draw.circle(surface, (65, 119, 67), (x+ox,y+oy), rad)
            for ox, oy in [(-8,-9),(6,-14),(12,-1),(-1,0)]:
                pygame.draw.circle(surface, (190, 65, 91), (x+ox,y+oy), 3)
        elif obj.kind == "crate":
            pygame.draw.ellipse(surface, (40, 61, 43), (x-19,y+10,38,10))
            pygame.draw.rect(surface, (135, 91, 53), (x-15,y-13,30,26), border_radius=3)
            pygame.draw.rect(surface, (190, 145, 81), (x-15,y-13,30,5), border_radius=2)
            pygame.draw.line(surface, (80, 57, 40), (x-11,y-7), (x+11,y+9), 3)
            pygame.draw.line(surface, (80, 57, 40), (x+11,y-7), (x-11,y+9), 3)
        if obj.kind != "crate" and obj.hp < obj.max_hp:
            bar(surface, x-18, y-43, 36, 4, obj.hp, obj.max_hp, (210, 174, 87))

    def draw_building(self, surface: pygame.Surface, b: Building) -> None:
        x, y = int(b.x-self.camera_x), int(b.y-self.camera_y)
        if b.kind == "floor":
            pygame.draw.rect(surface, (114, 88, 59), (x-24,y-24,48,48), border_radius=3)
            pygame.draw.rect(surface, (154, 120, 78), (x-21,y-21,42,42), 2)
            pygame.draw.line(surface, (92, 67, 47), (x-18,y-8), (x+18,y-8), 2)
            pygame.draw.line(surface, (92, 67, 47), (x-18,y+7), (x+18,y+7), 2)
        elif b.kind in ("wall", "door"):
            ww, hh = (18,48) if b.rotation else (48,18)
            pygame.draw.rect(surface, (81,61,44), (x-ww//2,y-hh//2+5,ww,hh), border_radius=3)
            pygame.draw.rect(surface, (154,111,68), (x-ww//2,y-hh//2,ww,hh), border_radius=3)
            if b.kind == "door":
                pygame.draw.circle(surface, (226,190,103), (x+(8 if not b.rotation else 0), y), 2)
            else:
                for i in range(3):
                    if b.rotation: pygame.draw.line(surface,(103,73,49),(x-ww//2+4+i*5,y-hh//2+3),(x-ww//2+4+i*5,y+hh//2-3),2)
                    else: pygame.draw.line(surface,(103,73,49),(x-ww//2+3,y-hh//2+4+i*5),(x+ww//2-3,y-hh//2+4+i*5),2)
        elif b.kind == "campfire":
            pygame.draw.ellipse(surface, (42, 63, 43), (x-20,y+8,40,11))
            pygame.draw.circle(surface, (104, 89, 67), (x,y), 16)
            for a in range(0, 360, 60):
                rad = math.radians(a)
                pygame.draw.line(surface,(93,64,43),(x-math.cos(rad)*12,y-math.sin(rad)*12),(x+math.cos(rad)*12,y+math.sin(rad)*12),4)
            if b.fuel > 0:
                pygame.draw.polygon(surface, (241, 153, 58), [(x,y-18),(x-8,y-2),(x,y+5),(x+9,y-3)])
                pygame.draw.polygon(surface, (255, 213, 112), [(x,y-11),(x-4,y),(x+2,y+2)])
            else:
                pygame.draw.circle(surface,(63,57,47),(x,y),5)
        elif b.kind == "chest":
            pygame.draw.ellipse(surface, (42, 63, 43), (x-18,y+11,36,9))
            pygame.draw.rect(surface, (118,78,47), (x-15,y-11,30,23), border_radius=4)
            pygame.draw.rect(surface, (164,112,62), (x-15,y-12,30,12), border_radius=4)
            pygame.draw.rect(surface, (207,173,96), (x-3,y-4,6,9), border_radius=2)

    def draw_wolf(self, surface: pygame.Surface, wolf: Wolf) -> None:
        x, y = int(wolf.x-self.camera_x), int(wolf.y-self.camera_y)
        body = (194, 193, 174) if wolf.hit_flash <= 0 else (245, 122, 102)
        pygame.draw.ellipse(surface, (42,60,44), (x-22,y+9,46,12))
        pygame.draw.ellipse(surface, (74,80,73), (x-19,y-11,37,23))
        pygame.draw.ellipse(surface, body, (x-19,y-15,37,22))
        pygame.draw.circle(surface, (166,166,151), (x+13,y-13), 10)
        pygame.draw.polygon(surface, (129,130,119), [(x+8,y-19),(x+7,y-32),(x+17,y-22)])
        pygame.draw.polygon(surface, (129,130,119), [(x+17,y-19),(x+23,y-28),(x+24,y-14)])
        pygame.draw.circle(surface, (226,185,104), (x+17,y-14), 2)
        pygame.draw.line(surface,(79,76,68),(x-16,y-3),(x-26,y-11),4)
        if wolf.hp < wolf.max_hp:
            bar(surface,x-18,y-38,36,4,wolf.hp,wolf.max_hp,(199,76,66))

    def draw_player(self, surface: pygame.Surface) -> None:
        x, y = int(self.player_x-self.camera_x), int(self.player_y-self.camera_y)
        pygame.draw.ellipse(surface, (38,59,41), (x-16,y+10,33,12))
        pygame.draw.ellipse(surface, (48,68,88), (x-12,y-7,24,24))
        pygame.draw.ellipse(surface, (67,104,121), (x-12,y-10,24,22))
        pygame.draw.circle(surface, (210,177,137), (x,y-18), 9)
        pygame.draw.arc(surface, (78,61,48), (x-9,y-27,19,15), math.pi, math.tau, 4)
        # Направление взгляда/оружия.
        mx, my = self.mouse_world
        ang = math.atan2(my-self.player_y, mx-self.player_x)
        ex, ey = x+math.cos(ang)*18, y-5+math.sin(ang)*18
        pygame.draw.line(surface,(211,185,139),(x,y-4),(int(ex),int(ey)),3)
        if self.attack_flash > 0:
            reach = 39 if self.active_item() != "spear" else 63
            end = (x+math.cos(ang)*reach, y-5+math.sin(ang)*reach)
            pygame.draw.line(surface,(245,218,153),(x,y-5),end,4)

    def day_overlay(self, surface: pygame.Surface) -> None:
        minute = self.day_time
        hour = minute/60
        # Сумерки плавно переходят в ночь.
        if 6.0 <= hour <= 18.0:
            darkness = 0
        elif 18.0 < hour < 21.0:
            darkness = int((hour-18)/3*145)
        elif 5.0 < hour < 6.0:
            darkness = int((6-hour)*145)
        else:
            darkness = 145
        if darkness:
            shade = pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA)
            shade.fill((12,20,39,darkness))
            surface.blit(shade,(0,0))
        # Костёр слегка подсвечивает область ночью.
        if darkness > 20:
            glow = pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA)
            for b in self.world.buildings:
                if b.kind == "campfire" and b.fuel > 0:
                    x,y=int(b.x-self.camera_x),int(b.y-self.camera_y)
                    pygame.draw.circle(glow,(255,153,54,24),(x,y),125)
                    pygame.draw.circle(glow,(255,174,75,17),(x,y),175)
            surface.blit(glow,(0,0),special_flags=pygame.BLEND_RGBA_ADD)

    def draw_hud(self, surface: pygame.Surface) -> None:
        # Статусы сверху слева.
        panel(surface, pygame.Rect(18,18,294,118), alpha=225)
        draw_text(surface,"ВЫЖИВАНИЕ",34,29,ACCENT,F_SMALL)
        draw_text(surface,"Здоровье",34,52,WHITE,F_SMALL)
        bar(surface,116,55,176,10,self.player_hp,100,(195,75,68))
        draw_text(surface,"Голод",34,76,WHITE,F_SMALL)
        bar(surface,116,79,176,10,self.hunger,100,(198,153,75))
        draw_text(surface,"Жажда",34,100,WHITE,F_SMALL)
        bar(surface,116,103,176,10,self.thirst,100,(75,153,190))
        # День и часы.
        minute = int(self.day_time)
        clock_text = f"{minute//60:02d}:{minute%60:02d}"
        panel(surface, pygame.Rect(WIDTH-218,18,200,58), alpha=220)
        draw_text(surface,f"ДЕНЬ {self.day}",WIDTH-200,27,ACCENT,F_SMALL)
        draw_text(surface,clock_text,WIDTH-200,45,WHITE,F_MED)
        # Миникарта.
        self.draw_minimap(surface)
        # Панель хотбара.
        slots_w = 5*66+12
        sx = WIDTH//2-slots_w//2
        sy = HEIGHT-86
        panel(surface,pygame.Rect(sx-8,sy-8,slots_w+16,70),alpha=220)
        for i,item in enumerate(self.hotbar):
            x=sx+i*66
            selected=(i==self.selected)
            pygame.draw.rect(surface,(82,88,67) if selected else (38,49,42),(x,sy,60,54),border_radius=8)
            pygame.draw.rect(surface,ACCENT if selected else (81,96,76),(x,sy,60,54),2,border_radius=8)
            pygame.draw.circle(surface,ITEM_COLORS.get(item,(150,150,150)),(x+30,sy+22),9)
            count=(self.inventory.get("cooked_meat",0)+self.inventory.get("berries",0)) if item == "food" else self.inventory.get(item,0)
            draw_text(surface,str(i+1),x+6,sy+4,MUTED,F_SMALL)
            if count: draw_text(surface,str(count),x+53,sy+4,WHITE,F_SMALL,"topright")
            slot_label = ("Еда" if item == "food" else ITEM_NAMES.get(item,item))
            draw_text(surface,slot_label[:8],x+30,sy+40,WHITE,F_SMALL,"midtop")
        # Стамина и подсказка взаимодействия.
        bar(surface,WIDTH//2-90,HEIGHT-111,180,5,self.stamina,100,(114,179,128),(45,55,45))
        self.draw_context_hint(surface)
        if self.notice_timer > 0:
            text = self.notice
            rect = F_MED.render(text,True,WHITE).get_rect(center=(WIDTH//2,HEIGHT-135))
            bg = rect.inflate(26,16)
            panel(surface,bg,alpha=230)
            surface.blit(F_MED.render(text,True,WHITE),rect)
        if self.build_mode:
            draw_text(surface,"СТРОИТЕЛЬСТВО",WIDTH//2,18,ACCENT,F_MED,"midtop")
            draw_text(surface,"1 Стена   2 Фундамент   3 Костёр   4 Сундук   5 Дверь   R Поворот",WIDTH//2,43,WHITE,F_SMALL,"midtop")
        if self.show_craft: self.draw_craft_panel(surface)
        if self.show_inventory: self.draw_inventory_panel(surface)
        if self.world_map_open: self.draw_large_map(surface)
        if self.dead:
            self.draw_death(surface)

    def draw_minimap(self, surface: pygame.Surface) -> None:
        rect=pygame.Rect(WIDTH-166,88,148,116)
        panel(surface,rect,alpha=225)
        inner=pygame.Rect(rect.x+7,rect.y+7,rect.w-14,rect.h-14)
        pygame.draw.rect(surface,(66,104,70),inner,border_radius=5)
        for lx,ly,rx,ry in self.world.lakes:
            px=inner.x+lx/WORLD_SIZE*inner.w
            py=inner.y+ly/WORLD_SIZE*inner.h
            pygame.draw.ellipse(surface,(65,139,158),(px-rx/WORLD_SIZE*inner.w,py-ry/WORLD_SIZE*inner.h,2*rx/WORLD_SIZE*inner.w,2*ry/WORLD_SIZE*inner.h))
        for b in self.world.buildings:
            px=inner.x+b.x/WORLD_SIZE*inner.w; py=inner.y+b.y/WORLD_SIZE*inner.h
            pygame.draw.circle(surface,(210,167,89),(int(px),int(py)),2)
        px=inner.x+self.player_x/WORLD_SIZE*inner.w
        py=inner.y+self.player_y/WORLD_SIZE*inner.h
        pygame.draw.circle(surface,(255,244,197),(int(px),int(py)),4)
        pygame.draw.circle(surface,(36,39,31),(int(px),int(py)),5,1)
        draw_text(surface,"M",rect.right-18,rect.bottom-16,MUTED,F_SMALL,"center")

    def draw_context_hint(self, surface: pygame.Surface) -> None:
        hint=""
        if self.build_mode: hint="ЛКМ — построить"
        elif self.show_craft: hint="Нажми C, чтобы закрыть"
        elif self.show_inventory: hint="I — закрыть инвентарь"
        elif self.nearest_resource(75) and self.nearest_resource(75).kind == "crate": hint="E — обыскать ящик"
        elif self.nearest_building("campfire",85): hint="E — положить мясо на костёр"
        else:
            for lx,ly,rx,ry in self.world.lakes:
                d=distance(self.player_x,self.player_y,lx,ly)
                if d < max(rx,ry)+50:
                    hint="E — напиться воды"; break
        if hint:
            draw_text(surface,hint,WIDTH//2,HEIGHT-28,MUTED,F_SMALL,"midbottom")
        else:
            draw_text(surface,"WASD движение  •  ЛКМ действие  •  E взаимодействие  •  C крафт  •  B стройка  •  M карта",WIDTH//2,HEIGHT-4,MUTED,F_SMALL,"midbottom")

    def draw_craft_panel(self, surface: pygame.Surface) -> None:
        rect=pygame.Rect(WIDTH-360,105,340,min(520,HEIGHT-130))
        panel(surface,rect,alpha=248)
        draw_text(surface,"МАСТЕРСКАЯ",rect.x+18,rect.y+17,ACCENT,F_BIG)
        draw_text(surface,"Нажми на рецепт, чтобы создать предмет",rect.x+18,rect.y+57,MUTED,F_SMALL)
        row_y=rect.y+83
        for i,(item,name,cost,desc) in enumerate(RECIPES):
            r=pygame.Rect(rect.x+12,row_y+i*58,316,52)
            can=self.has_cost(cost)
            pygame.draw.rect(surface,(49,66,51) if can else (42,48,43),r,border_radius=8)
            pygame.draw.rect(surface,(92,117,82) if can else (67,75,65),r,1,border_radius=8)
            pygame.draw.circle(surface,ITEM_COLORS.get(item,(160,160,150)),(r.x+21,r.y+25),8)
            draw_text(surface,f"{i+1}. {name}",r.x+39,r.y+7,WHITE if can else MUTED,F_MED)
            draw_text(surface,desc,r.x+39,r.y+29,MUTED,F_SMALL)
            cost_text="   ".join(f"{ITEM_NAMES.get(k,k)} {v}" for k,v in cost.items())
            draw_text(surface,cost_text,r.right-8,r.y+26,ACCENT if can else (132,121,99),F_SMALL,"midright")
        draw_text(surface,"C — закрыть",rect.x+18,rect.bottom-26,MUTED,F_SMALL)

    def draw_inventory_panel(self, surface: pygame.Surface) -> None:
        rect=pygame.Rect(WIDTH-370,110,350,HEIGHT-140)
        panel(surface,rect,alpha=248)
        draw_text(surface,"РЮКЗАК",rect.x+18,rect.y+16,ACCENT,F_BIG)
        draw_text(surface,"Предметы и количество",rect.x+18,rect.y+56,MUTED,F_SMALL)
        items=[(k,v) for k,v in self.inventory.items() if v>0]
        if not items: draw_text(surface,"Пока пусто",rect.x+22,rect.y+100,MUTED,F_MED)
        for i,(key,value) in enumerate(sorted(items)):
            yy=rect.y+91+i*31
            pygame.draw.circle(surface,ITEM_COLORS.get(key,(150,150,150)),(rect.x+29,yy+9),7)
            draw_text(surface,ITEM_NAMES.get(key,key),rect.x+47,yy,WHITE,F_MED)
            draw_text(surface,str(value),rect.right-24,yy,ACCENT,F_MED,"topright")
        draw_text(surface,"Пробел — использовать выбранный предмет",rect.x+18,rect.bottom-42,MUTED,F_SMALL)
        draw_text(surface,"I — закрыть",rect.x+18,rect.bottom-22,MUTED,F_SMALL)

    def draw_large_map(self, surface: pygame.Surface) -> None:
        overlay=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); overlay.fill((9,17,14,205)); surface.blit(overlay,(0,0))
        rect=pygame.Rect(WIDTH//2-340,HEIGHT//2-280,680,560)
        panel(surface,rect,alpha=255)
        draw_text(surface,"КАРТА ОСТРОВА",rect.centerx,rect.y+18,ACCENT,F_BIG,"midtop")
        m=pygame.Rect(rect.x+25,rect.y+70,rect.w-50,rect.h-95)
        pygame.draw.rect(surface,(74,113,74),m,border_radius=8)
        for lx,ly,rx,ry in self.world.lakes:
            px=m.x+lx/WORLD_SIZE*m.w; py=m.y+ly/WORLD_SIZE*m.h
            pygame.draw.ellipse(surface,(66,145,164),(px-rx/WORLD_SIZE*m.w,py-ry/WORLD_SIZE*m.h,2*rx/WORLD_SIZE*m.w,2*ry/WORLD_SIZE*m.h))
        for b in self.world.buildings:
            px=m.x+b.x/WORLD_SIZE*m.w; py=m.y+b.y/WORLD_SIZE*m.h
            pygame.draw.circle(surface,(221,176,92),(int(px),int(py)),4)
        px=m.x+self.player_x/WORLD_SIZE*m.w; py=m.y+self.player_y/WORLD_SIZE*m.h
        pygame.draw.circle(surface,(255,246,193),(int(px),int(py)),7)
        draw_text(surface,"M или Esc — закрыть карту",rect.centerx,rect.bottom-15,MUTED,F_SMALL,"midbottom")

    def draw_death(self, surface: pygame.Surface) -> None:
        shade=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); shade.fill((12,8,8,180)); surface.blit(shade,(0,0))
        draw_text(surface,"ТЫ ПОГИБ",WIDTH//2,HEIGHT//2-55,(231,119,94),F_TITLE,"center")
        draw_text(surface,"Нажми Enter, чтобы вернуться к лагерю",WIDTH//2,HEIGHT//2+8,WHITE,F_MED,"center")
        draw_text(surface,"Содержимое рюкзака сохранено.",WIDTH//2,HEIGHT//2+39,MUTED,F_SMALL,"center")

    def draw_title(self, surface: pygame.Surface) -> None:
        surface.fill((27,44,37))
        # Атмосферный фон с лесом.
        for i in range(18):
            x=(i*91+40)%WIDTH; y=HEIGHT-80-(i%4)*22
            pygame.draw.circle(surface,(45+i%3*8,78+i%4*5,54),(x,y),90+i%3*15)
        pygame.draw.rect(surface,(80,112,72),(0,HEIGHT-145,WIDTH,145))
        pygame.draw.rect(surface,(120,91,59),(0,HEIGHT-42,WIDTH,42))
        draw_text(surface,"WILDLANDS",WIDTH//2,105,ACCENT,F_TITLE,"midtop")
        draw_text(surface,"ПОСЛЕДНИЙ ПРИЮТ",WIDTH//2,170,WHITE,F_BIG,"midtop")
        draw_text(surface,"Выживай. Строй. Исследуй. Не дай ночи застать тебя врасплох.",WIDTH//2,222,MUTED,F_MED,"midtop")
        # Мини-сцена.
        pygame.draw.ellipse(surface,(39,67,43),(WIDTH//2-210,HEIGHT-225,420,75))
        pygame.draw.rect(surface,(110,78,48),(WIDTH//2-6,HEIGHT-255,12,65),border_radius=4)
        pygame.draw.circle(surface,(61,113,67),(WIDTH//2,HEIGHT-283),42)
        pygame.draw.circle(surface,(83,139,79),(WIDTH//2-14,HEIGHT-292),25)
        pygame.draw.circle(surface,(203,119,55),(WIDTH//2+95,HEIGHT-197),15)
        pygame.draw.polygon(surface,(239,175,74),[(WIDTH//2+95,HEIGHT-219),(WIDTH//2+82,HEIGHT-194),(WIDTH//2+98,HEIGHT-180),(WIDTH//2+109,HEIGHT-198)])
        btn=pygame.Rect(WIDTH//2-145,HEIGHT-130,290,58)
        pygame.draw.rect(surface,(176,139,73),btn,border_radius=12)
        pygame.draw.rect(surface,(226,192,119),btn,2,border_radius=12)
        draw_text(surface,"НАЧАТЬ ВЫЖИВАНИЕ",btn.centerx,btn.centery,INK,F_MED,"center")
        draw_text(surface,"Enter — новая игра     F9 — загрузить сохранение",WIDTH//2,HEIGHT-49,MUTED,F_SMALL,"midbottom")
        draw_text(surface,"Python + Pygame  |  Открытый процедурный мир",WIDTH//2,HEIGHT-18,(113,141,111),F_SMALL,"midbottom")

    def draw_pause(self, surface: pygame.Surface) -> None:
        shade=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); shade.fill((8,13,11,190)); surface.blit(shade,(0,0))
        draw_text(surface,"ПАУЗА",WIDTH//2,HEIGHT//2-92,ACCENT,F_TITLE,"center")
        draw_text(surface,"Enter — продолжить",WIDTH//2,HEIGHT//2-12,WHITE,F_MED,"center")
        draw_text(surface,"F5 — сохранить мир",WIDTH//2,HEIGHT//2+22,MUTED,F_MED,"center")
        draw_text(surface,"Esc — вернуться в игру",WIDTH//2,HEIGHT//2+56,MUTED,F_MED,"center")

    def draw(self) -> None:
        if self.menu == "title":
            self.draw_title(screen)
        else:
            screen.fill((70,106,69))
            self.draw_world(screen)
            self.day_overlay(screen)
            self.draw_hud(screen)
            if self.paused: self.draw_pause(screen)
        if pygame.display.get_driver() == "android":
            draw_mobile_controls(surface)
        pygame.display.flip()


def draw_mobile_controls(surface: pygame.Surface) -> None:
    # Простые полупрозрачные сенсорные кнопки для Android.
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    w, h = surface.get_size()
    cx, cy = int(w * .13), int(h * .78)
    for key, ox, oy, label in [(pygame.K_w,0,-58,"▲"),(pygame.K_s,0,58,"▼"),(pygame.K_a,-58,0,"◀"),(pygame.K_d,58,0,"▶")]:
        pygame.draw.circle(overlay, (18,25,22,145), (cx+ox,cy+oy), 27)
        pygame.draw.circle(overlay, (220,220,205,170), (cx+ox,cy+oy), 27, 2)
        draw_text(overlay,label,cx+ox,cy+oy,(245,245,230),font(22,True),"center")
    actions = [("E",pygame.K_e),("CRAFT",pygame.K_c),("BUILD",pygame.K_b),("BAG",pygame.K_i),("USE",pygame.K_SPACE)]
    for i,(label,key) in enumerate(actions):
        x = int(w*.76) + (i%2)*66
        y = int(h*.67) + (i//2)*58
        pygame.draw.circle(overlay,(18,25,22,155),(x,y),25)
        pygame.draw.circle(overlay,(220,220,205,180),(x,y),25,2)
        draw_text(overlay,label,x,y,(245,245,230),font(12,True),"center")
    surface.blit(overlay,(0,0))


# ------------------------------ ОСНОВНОЙ ЦИКЛ -----------------------------
def main() -> None:
    global WIDTH, HEIGHT, screen
    game = Game()
    while game.running:
        dt = min(clock.tick(FPS)/1000.0, 0.04)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.running = False
            elif event.type == pygame.VIDEORESIZE:
                WIDTH, HEIGHT = max(900,event.w), max(600,event.h)
                screen = pygame.display.set_mode((WIDTH,HEIGHT),pygame.RESIZABLE)
            elif event.type == pygame.FINGERDOWN:
                tx, ty = int(event.x * WIDTH), int(event.y * HEIGHT)
                TOUCHES[event.finger_id] = (tx, ty)
                if tx < WIDTH * .27 and ty > HEIGHT * .58:
                    cx, cy = int(WIDTH*.13), int(HEIGHT*.78)
                    dx, dy = tx-cx, ty-cy
                    MOBILE_KEYS.clear()
                    if abs(dx) > abs(dy): MOBILE_KEYS.add(pygame.K_d if dx > 0 else pygame.K_a)
                    elif abs(dy) > 12: MOBILE_KEYS.add(pygame.K_s if dy > 0 else pygame.K_w)
                elif tx > WIDTH*.66 and ty > HEIGHT*.55:
                    col = 0 if tx < WIDTH*.76+33 else 1
                    row = max(0, min(2, int((ty-HEIGHT*.67)//58)))
                    idx = row*2+col
                    actions = [pygame.K_e, pygame.K_c, pygame.K_b, pygame.K_i, pygame.K_SPACE]
                    if idx < len(actions): game.handle_key(actions[idx])
                elif game.menu == "title":
                    game.start_game(True)
                else:
                    game.handle_mouse((tx,ty),1)
            elif event.type == pygame.FINGERUP:
                TOUCHES.pop(event.finger_id, None)
                MOBILE_KEYS.clear()
            elif event.type == pygame.FINGERMOTION:
                if event.finger_id in TOUCHES:
                    tx, ty = int(event.x * WIDTH), int(event.y * HEIGHT)
                    TOUCHES[event.finger_id] = (tx,ty)
                    if tx < WIDTH*.27 and ty > HEIGHT*.58:
                        cx, cy = int(WIDTH*.13), int(HEIGHT*.78)
                        dx, dy = tx-cx, ty-cy
                        MOBILE_KEYS.clear()
                        if abs(dx) > abs(dy): MOBILE_KEYS.add(pygame.K_d if dx > 0 else pygame.K_a)
                        elif abs(dy) > 12: MOBILE_KEYS.add(pygame.K_s if dy > 0 else pygame.K_w)
            elif event.type == pygame.KEYDOWN:
                if game.world_map_open and event.key in (pygame.K_m, pygame.K_ESCAPE):
                    game.world_map_open = False
                else:
                    game.handle_key(event.key)
            elif event.type == pygame.MOUSEMOTION:
                if game.menu == "game":
                    game.mouse_world=(event.pos[0]+game.camera_x,event.pos[1]+game.camera_y)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if game.menu == "title" and event.button == 1:
                    game.start_game(True)
                elif event.button == 1:
                    game.handle_mouse(event.pos,event.button)
                elif event.button == 3 and game.menu == "game" and not game.paused:
                    game.use_item()
        if game.menu == "game":
            game.update(dt)
            # Позиция мыши учитывает перемещение камеры.
            mx,my=pygame.mouse.get_pos()
            game.mouse_world=(mx+game.camera_x,my+game.camera_y)
        game.draw()
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
