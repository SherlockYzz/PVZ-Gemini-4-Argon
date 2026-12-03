# -*- coding: utf-8 -*-
"""Level progression and rewards.
Loads plant unlock order and per-level rewards from `config/game_data.json` & `ARTIFACTS`.
"""

from dataclasses import dataclass, field
from typing import Optional
from config.data_loader import load_game_data
from domain.spec.artifacts import ARTIFACTS


@dataclass(frozen=True)
class LevelReward:
    plants: list[str] = field(default_factory=list)
    artifact: Optional[str] = None
    artifact_name: Optional[str] = None
    artifact_desc: Optional[str] = None


_RAW_DATA = load_game_data()
UNLOCK_ORDER: list[str] = list(_RAW_DATA.get("unlock_order", []))


def _build_rewards() -> dict[int, LevelReward]:
    raw_rewards = _RAW_DATA.get("rewards", {})
    result: dict[int, LevelReward] = {}
    for k, cfg in raw_rewards.items():
        art_id = cfg.get("artifact")
        art_spec = ARTIFACTS.get(art_id) if art_id else None
        result[int(k)] = LevelReward(
            plants=list(cfg.get("plants", [])),
            artifact=art_id,
            artifact_name=art_spec.name if art_spec else None,
            artifact_desc=art_spec.description if art_spec else None,
        )
    return result


LEVEL_REWARDS: dict[int, LevelReward] = _build_rewards()
