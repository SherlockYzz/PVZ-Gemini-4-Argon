# -*- coding: utf-8 -*-
"""Session and Progress model.
Tracks career progress, unlocked plants/artifacts, seed selections, and options.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Session:
    current_level_idx: int = 0
    highest_level: int = 0
    unlocked_plants: set[str] = field(default_factory=lambda: {"sunflower", "peashooter"})
    unlocked_artifacts: set[str] = field(default_factory=set)
    endless_best_wave: int = 0

    # 用户偏好设置
    auto_sun_enabled: bool = True
    speed_multiplier: float = 1.0
    sound_enabled: bool = True
    music_enabled: bool = True
    is_fullscreen: bool = False

    # 局内选卡与交互瞬时状态
    selected_seeds: list[str] = field(default_factory=list)
    seed_cooldowns: dict[str, float] = field(default_factory=dict)
    active_seed_idx: Optional[int] = None
    active_shovel: bool = False
    game_mode: str = "menu"
    menu_chapter_idx: int = 0
    cob_targeting_col_row: Optional[tuple[int, int]] = None

    @property
    def max_seed_slots(self) -> int:
        # 51 关战役中，通关 5-5 (id=44 -> highest_level >= 45 或 master_belt) 解锁 10 格满编卡槽
        if "master_belt" in self.unlocked_artifacts or self.highest_level >= 45:
            return 10
        # 通关 3-10 (id=29 -> highest_level >= 30 或 belt_9) 解锁 9 格战术腰带
        if "belt_9" in self.unlocked_artifacts or self.highest_level >= 30:
            return 9
        return 8

    @property
    def has_auto_sun(self) -> bool:
        """是否已解锁磁能自动吸阳光功能。"""
        return "auto_sun_magnet" in self.unlocked_artifacts or self.highest_level >= 20
