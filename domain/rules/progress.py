# -*- coding: utf-8 -*-
"""Progress, victory, and defeat rules.
Handles wave spawn triggering, defeat boundary detection, endless wave escalation, and reward unlocks.
"""

from typing import Optional
from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.session import Session
from domain.model.zombie import Zombie
from domain.model.particle import FloatingText
from domain.spec.levels import LEVELS
from domain.spec.rewards import LEVEL_REWARDS, LevelReward
from domain.rules.wave_builder import generate_endless_wave
from domain.rules.environment import spawn_zombies_from_tombstones


def check_progress(world: World, session: Session, dt: float) -> Optional[LevelReward]:
    world.game_time += dt

    # 1. 触发到点刷新的僵尸（及旗帜大波提示 / 墓碑伏兵钻出）
    wave = world.wave_state
    remaining_spawns = []
    for sp in wave.pending_spawns:
        if world.game_time >= sp["spawn_time"]:
            row = sp["row"]
            spawn_x = world.layout.grid_right + 50
            ground_y = world.layout.get_row_ground_y(row)
            new_zombie = Zombie.create(sp["spec_id"], row, spawn_x, ground_y)
            world.zombies.append(new_zombie)
            wave.spawned_count += 1

            fi = sp.get("flag_index")
            if fi is not None and fi not in wave.triggered_flags:
                wave.triggered_flags.add(fi)
                is_final = bool(sp.get("is_final_flag", False))
                world.banner_text = t("combat.floating.final_wave" if is_final else "combat.floating.huge_wave")
                world.banner_timer = 3.2
                if is_final:
                    wave.final_wave_triggered = True
                tomb_spawned = spawn_zombies_from_tombstones(world)
                if tomb_spawned > 0:
                    wave.total_zombies += tomb_spawned
                    wave.spawned_count += tomb_spawned
        else:
            remaining_spawns.append(sp)
    wave.pending_spawns = remaining_spawns

    # 2. 失败判定：任意非魅惑敌方僵尸突破房屋警戒线
    defeat_offset = float(get_balance("display", "defeat_line_offset", 35))
    defeat_line = world.layout.grid_x - defeat_offset
    for z in world.zombies:
        if z.is_alive and not z.hypnotized and z.x < defeat_line:
            world.is_game_over = True
            return None

    # 3. 胜利与无尽波次递进判定
    alive_enemies = [z for z in world.zombies if z.is_alive and not z.hypnotized]
    wave.killed_count = max(0, wave.total_zombies - len(alive_enemies) - len(wave.pending_spawns))

    if wave.is_all_spawned and len(alive_enemies) == 0:
        idx = max(0, min(len(LEVELS) - 1, session.current_level_idx))
        level_spec = LEVELS[idx]

        # 无尽模式：生成下一波更强尸潮并奖励阳光
        if level_spec.is_endless:
            wave.wave_index += 1
            new_spawns = generate_endless_wave(wave.wave_index, base_time=world.game_time)
            wave.pending_spawns = new_spawns
            wave.total_zombies += len(new_spawns)
            sun_bonus = int(get_balance("economy", "endless_wave_sun_bonus", 150))
            world.sun += sun_bonus
            session.endless_best_wave = max(session.endless_best_wave, wave.wave_index)
            world.floating_texts.append(
                FloatingText(
                    text=t("combat.floating.endless_wave_banner", wave=wave.wave_index, bonus=sun_bonus, next_wave=wave.wave_index + 1),
                    x=240,
                    y=135,
                    color=(255, 225, 70),
                    lifetime=3.0,
                    vy=-14.0,
                )
            )
            return None

        # 普通战役关卡胜利
        world.is_victory = True
        reward = LEVEL_REWARDS.get(idx)
        if reward:
            for p in reward.plants:
                session.unlocked_plants.add(p)
            if reward.artifact:
                session.unlocked_artifacts.add(reward.artifact)

        if idx >= session.highest_level:
            session.highest_level = min(len(LEVELS) - 1, idx + 1)
        session.menu_chapter_idx = LEVELS[session.highest_level].chapter

        return reward

    return None
