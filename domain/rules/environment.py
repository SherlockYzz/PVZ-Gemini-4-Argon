# -*- coding: utf-8 -*-
"""战场环境规则模块。

负责墓碑随机部署与大波钻出机制、冰车冰道持续与清除、暗夜浓雾光照判定及波次横幅计时。
"""

import math
import random
from typing import Optional
from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.zombie import Zombie
from domain.model.particle import CombatParticle, FloatingText


def populate_tombstones(world: World, count: int, rng: Optional[random.Random] = None) -> None:
    """在右半场陆地草坪格生成指定数量的墓碑。"""
    if count <= 0:
        return
    if rng is None:
        rng = random.Random()

    candidates = [
        (col, row)
        for col in range(max(4, world.layout.cols - 4), world.layout.cols)
        for row in range(world.layout.rows)
        if not world.layout.is_water_tile(col, row)
        and (col, row) not in world.tombstones
        and (col, row) not in world.plants
    ]
    rng.shuffle(candidates)
    for cell in candidates[:count]:
        world.tombstones.add(cell)


def spawn_zombies_from_tombstones(world: World, rng: Optional[random.Random] = None) -> int:
    """一大波或最终波来袭时，从场上尚存墓碑破土冒出伏兵僵尸。"""
    if not world.tombstones:
        return 0
    if rng is None:
        rng = random.Random()

    pool_types = ["basic", "cone", "bucket", "screendoor"]
    spawned = 0
    for (col, row) in list(world.tombstones):
        cx, _ = world.layout.get_cell_center(col, row)
        gy = world.layout.get_row_ground_y(row)
        z_type = rng.choice(pool_types)
        world.zombies.append(Zombie.create(z_type, row, float(cx), float(gy)))
        world.floating_texts.append(FloatingText(t("combat.floating.tomb_spawn"), cx, gy - 45, (205, 190, 235)))
        for _ in range(6):
            world.particles.append(
                CombatParticle(
                    kind="ash",
                    x=cx + random.uniform(-16, 16),
                    y=gy - 8,
                    vx=random.uniform(-45, 45),
                    vy=random.uniform(-65, -15),
                    color=(110, 95, 85),
                    size=random.uniform(5.0, 9.0),
                    lifetime=0.4,
                )
            )
        spawned += 1
    return spawned


def clear_ice_row(world: World, row: int) -> bool:
    """融化整条横行上的冰道残留。返回是否融化了至少一格。"""
    removed = False
    for k in [cell for cell in world.ice_trails if cell[1] == row]:
        del world.ice_trails[k]
        removed = True
    return removed


def is_fog_cleared_at(world: World, x: float, y: float) -> bool:
    """判定某屏幕位置是否处于三叶草全局驱雾期内或被路灯花照亮。"""
    if not world.has_fog or world.fog_clear_timer > 0:
        return True
    radius = float(get_balance("combat", "plantern_fog_radius", 240.0))
    for plant in world.plants.values():
        if plant.is_alive and plant.spec_id == "plantern":
            if math.hypot(plant.x - x, plant.y - y) <= radius:
                return True
    return False


def update_environment(world: World, dt: float) -> None:
    """推进迷雾驱散计时、冰道融化与屏幕大波横幅倒计时。"""
    if world.fog_clear_timer > 0:
        world.fog_clear_timer = max(0.0, world.fog_clear_timer - dt)

    if world.banner_timer > 0:
        world.banner_timer = max(0.0, world.banner_timer - dt)
        if world.banner_timer <= 0:
            world.banner_text = ""

    for cell in list(world.ice_trails.keys()):
        rem = world.ice_trails[cell] - dt
        if rem <= 0:
            del world.ice_trails[cell]
        else:
            world.ice_trails[cell] = rem
