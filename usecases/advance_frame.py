# -*- coding: utf-8 -*-
"""Frame advance use case.
Drives a single deterministic battle simulation tick.
"""

from typing import Optional
from domain.model.world import World
from domain.model.session import Session
from domain.spec.levels import LEVELS
from domain.spec.rewards import LevelReward
from domain.rules.economy import update_economy
from domain.rules.combat import update_combat
from domain.rules.projectile_rules import update_projectiles
from domain.rules.progress import check_progress


def advance_battle_frame(world: World, session: Session, dt: float) -> Optional[LevelReward]:
    # 应用倍速倍率
    effective_dt = dt * session.speed_multiplier

    # 1. 更新植物卡牌冷却时间
    for seed, cd in list(session.seed_cooldowns.items()):
        if cd > 0:
            session.seed_cooldowns[seed] = max(0.0, cd - effective_dt)

    # 2. 更新屏幕震动衰减
    world.shake.update(effective_dt)

    # 3. 每帧重建行级空间索引
    world.rebuild_spatial_index()

    # 4. 更新阳光经济（区分昼夜自然阳光间隔）
    idx = max(0, min(len(LEVELS) - 1, session.current_level_idx))
    is_night = "night" in LEVELS[idx].theme
    update_economy(world, session, effective_dt, is_night=is_night)

    # 5. 更新战斗交互（植物行为、僵尸 AI、割草机）
    update_combat(world, session, effective_dt)

    # 6. 更新弹道运动与命中碰撞
    update_projectiles(world, effective_dt)

    # 7. 判定刷怪、无尽波次推进与胜负结算
    reward = check_progress(world, session, effective_dt)

    # 8. 更新漂浮文字与粒子特效
    for ft in world.floating_texts:
        ft.age += effective_dt
        ft.y += ft.vy * effective_dt

    for pt in world.particles:
        pt.age += effective_dt
        pt.x += pt.vx * effective_dt
        pt.y += pt.vy * effective_dt

    # 9. 清理已死亡或过期的实体
    world.remove_dead_entities()

    return reward
