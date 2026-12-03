# -*- coding: utf-8 -*-
"""割草机与清扫车防线规则。"""

from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.session import Session
from domain.model.particle import FloatingText
from domain.rules.damage import apply_damage


def update_mowers(world: World, session: Session, dt: float) -> None:
    """检测触发割草机并横向清除同道僵尸。"""
    for mower in world.mowers:
        if not mower.active:
            continue

        if not mower.triggered:
            for z in world.get_zombies_in_row(mower.row):
                if z.is_alive and not z.hypnotized and not z.underground and z.x <= world.layout.grid_x + 12:
                    mower.trigger()
                    break

        if mower.triggered:
            mower.update(dt)
            for z in world.get_zombies_in_row(mower.row):
                if z.is_alive and not z.underground and abs(z.x - mower.x) < 42:
                    apply_damage(z, 9999.0, is_ash=True)

            if not mower.active and "golden_mower" in session.unlocked_artifacts:
                bonus = int(get_balance("economy", "golden_mower_bonus", 200))
                world.sun += bonus
                world.floating_texts.append(
                    FloatingText(t("combat.floating.golden_mower", bonus=bonus), mower.x, mower.y, (255, 215, 0))
                )
