# -*- coding: utf-8 -*-
"""Wave builder and level pacing rules.
Pure generation of timed spawn queues respecting land/pool lane constraints.
"""

import random
from typing import Optional
from config.data_loader import get_balance
from domain.spec.levels import LevelSpec
from domain.spec.zombies import ZOMBIES
from domain.model.wave import WaveState


def build_level_waves(level: LevelSpec, rng: Optional[random.Random] = None) -> WaveState:
    if rng is None:
        rng = random.Random()

    total_count = max(1, level.zombie_count)
    flag_waves = max(1, min(level.flag_waves, total_count))
    state = WaveState(level_id=level.id, total_zombies=total_count, total_waves=flag_waves)

    zombie_types = [k for k in level.zombie_weights.keys() if k != "flag"]
    weights = [float(level.zombie_weights[k]) for k in zombie_types]
    if not zombie_types:
        zombie_types = list(level.zombie_weights.keys())
        weights = list(level.zombie_weights.values())

    layout = level.layout
    water_rows = sorted(list(layout.pool_rows)) if level.is_pool else []
    land_rows = [r for r in range(layout.rows) if r not in water_rows]

    # 计算大波旗帜在总波次中的分布索引
    if flag_waves == 1:
        raw_anchors = [0.82]
    elif flag_waves == 2:
        raw_anchors = [0.48, 0.88]
    elif flag_waves == 3:
        raw_anchors = [0.32, 0.64, 0.90]
    else:
        raw_anchors = [(k + 1) / (flag_waves + 0.35) for k in range(flag_waves)]

    flag_indices: list[int] = []
    for anchor in raw_anchors:
        idx = min(total_count - 1, max(0, int(total_count * anchor)))
        while idx in flag_indices and idx + 1 < total_count:
            idx += 1
        if idx not in flag_indices:
            flag_indices.append(idx)
    flag_indices.sort()
    state.flag_ratios = [round(idx / max(1, total_count), 4) for idx in flag_indices]
    flag_idx_map = {
        idx: (fi, fi == len(flag_indices) - 1) for fi, idx in enumerate(flag_indices)
    }

    current_time = float(get_balance("waves", "first_wave_delay", 14.0))
    early_min = float(get_balance("waves", "early_interval_min", 8.0))
    early_max = float(get_balance("waves", "early_interval_max", 11.5))
    mid_ratio = float(get_balance("waves", "mid_pause_ratio", 0.55))
    mid_extra = float(get_balance("waves", "mid_pause_extra", 12.0))
    norm_min = float(get_balance("waves", "normal_interval_min", 2.8))
    norm_max = float(get_balance("waves", "normal_interval_max", 5.4))

    spawn_queue = []
    rush_remaining = 0

    for i in range(total_count):
        flag_info = flag_idx_map.get(i)
        if flag_info is not None:
            z_type = "flag"
        elif i < 2 and "basic" in zombie_types:
            z_type = "basic"
        else:
            z_type = rng.choices(zombie_types, weights=weights, k=1)[0]
        z_spec = ZOMBIES[z_type]

        if level.is_pool and z_spec.is_water and water_rows:
            target_row = rng.choice(water_rows)
        else:
            target_row = rng.choice(land_rows) if land_rows else rng.choice(water_rows)

        if i == 0:
            pass
        elif flag_info is not None:
            current_time += 6.5
            rush_remaining = 3
        elif rush_remaining > 0:
            current_time += rng.uniform(0.6, 1.4)
            rush_remaining -= 1
        elif i < 4:
            current_time += rng.uniform(early_min, early_max)
        elif i == int(total_count * mid_ratio):
            current_time += mid_extra
        else:
            current_time += rng.uniform(norm_min, norm_max)

        entry = {
            "spawn_time": current_time,
            "spec_id": z_type,
            "row": target_row,
        }
        if flag_info is not None:
            entry["flag_index"] = flag_info[0]
            entry["is_final_flag"] = flag_info[1]
        spawn_queue.append(entry)

    state.pending_spawns = spawn_queue
    return state


def generate_endless_wave(
    wave_num: int,
    base_time: float = 0.0,
    rng: Optional[random.Random] = None,
) -> list[dict]:
    """为无尽模式生成难度递增的下一波僵尸队列。"""
    if rng is None:
        rng = random.Random()

    base_cnt = int(get_balance("waves", "endless_base_count", 14))
    per_wave = int(get_balance("waves", "endless_per_wave_count", 6))
    max_cnt = int(get_balance("waves", "endless_max_count", 65))
    count = min(max_cnt, base_cnt + wave_num * per_wave)
    z_types = [
        "basic", "cone", "bucket", "runner", "pole", "newspaper",
        "screendoor", "trash", "football", "ducky", "cone_ducky",
        "snorkel", "dolphin", "balloon", "backup",
    ]
    if wave_num >= 2:
        z_types.extend(["digger", "jackbox", "dancing", "bucket_ducky"])
    if wave_num >= 3:
        z_types.extend(["gargantuar", "zomboni", "black_football"])
    if wave_num >= 4:
        z_types.append("jalapeno_zombie")

    spawns = []
    cur_t = base_time + 6.0
    for i in range(count):
        if i == 0:
            z_type = "flag"
        else:
            z_type = rng.choice(z_types)
        z_spec = ZOMBIES[z_type]
        row = rng.choice([2, 3]) if z_spec.is_water else rng.choice([0, 1, 4, 5])
        cur_t += rng.uniform(1.4, 3.6) if wave_num >= 3 else rng.uniform(1.8, 4.0)
        entry = {
            "spawn_time": cur_t,
            "spec_id": z_type,
            "row": row,
        }
        if i == 0:
            entry["flag_index"] = wave_num
            entry["is_final_flag"] = False
        spawns.append(entry)
    return spawns
