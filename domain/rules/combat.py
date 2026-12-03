# -*- coding: utf-8 -*-
"""Combat loop orchestrator.
Clean facade delegating to single-responsibility environment, plant, zombie, and mower rules.
"""

from domain.model.world import World
from domain.model.session import Session
from domain.rules.environment import update_environment
from domain.rules.plant_behaviors import update_plants
from domain.rules.zombie_ai import update_zombies
from domain.rules.mowers import update_mowers


def update_combat(world: World, session: Session, dt: float) -> None:
    """推进单帧战场交互：环境效果 -> 植物技能 -> 僵尸 AI -> 割草机防线。"""
    update_environment(world, dt)
    update_plants(world, dt)
    update_zombies(world, dt)
    update_mowers(world, session, dt)
