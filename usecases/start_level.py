# -*- coding: utf-8 -*-
"""Start level use case.
Prepares the battlefield, layout, mowers, initial sun, and wave pacing for the selected level.
"""

from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.session import Session
from domain.model.plant import Plant
from domain.model.mower import Mower
from domain.spec.levels import LEVELS
from domain.rules.wave_builder import build_level_waves
from domain.rules.environment import populate_tombstones


def start_level(level_idx: int, session: Session) -> World:
    level_idx = max(0, min(len(LEVELS) - 1, level_idx))
    level = LEVELS[level_idx]
    session.current_level_idx = level_idx

    # 若进入泳池或屋顶关但尚未解锁载体，保底拥有睡莲 / 花盆
    if level.is_pool:
        session.unlocked_plants.add("lilypad")
    if level.is_roof:
        session.unlocked_plants.add("flowerpot")

    layout = level.layout

    # 计算初始阳光（含阳光储蓄罐神器加成）
    initial_sun = level.initial_sun
    if "sun_vault" in session.unlocked_artifacts:
        initial_sun += int(get_balance("economy", "sun_vault_bonus", 50))

    # 为每一行生成割草机/泳池清扫车
    mowers = []
    for r in range(layout.rows):
        is_pool_mower = level.is_pool and (r in layout.pool_rows)
        mowers.append(Mower(row=r, x=layout.grid_x - 30, y=layout.get_row_center_y(r), is_pool=is_pool_mower))

    wave_state = build_level_waves(level)

    world = World(
        layout=layout,
        mowers=mowers,
        wave_state=wave_state,
        sun=initial_sun,
        has_fog=level.has_fog,
        banner_text=t("combat.floating.wave_ready"),
        banner_timer=2.4,
    )

    # 黑夜与迷雾关卡生成墓碑
    if level.tombstone_count > 0:
        populate_tombstones(world, level.tombstone_count)

    # 屋顶关卡开局预铺左侧 0~2 列花盆（贴合原版前场自带栽培花盆开局体验）
    if level.is_roof:
        for col in range(min(3, layout.cols)):
            for row in range(layout.rows):
                cx, cy = layout.get_cell_center(col, row)
                world.carriers[(col, row)] = Plant.create("flowerpot", col, row, cx, cy)

    world.rebuild_spatial_index()

    # 重置选卡冷却与持卡状态
    session.seed_cooldowns = {p: 0.0 for p in session.selected_seeds}
    session.active_seed_idx = None
    session.active_shovel = False

    return world
