# -*- coding: utf-8 -*-
"""Zombie specifications for all 17 authentic zombies.
Data-driven design: numerical balance is loaded from `config/game_data.json`
and localized names/tips from `config/texts.json`.
"""

from dataclasses import dataclass
from typing import Optional
from config.data_loader import load_game_data, load_texts


@dataclass(frozen=True)
class ZombieSpec:
    id: str
    name: str
    max_hp: float
    speed: float
    damage: float
    is_water: bool = False
    shield_hp: float = 0.0
    shield_type: Optional[str] = None
    can_vault: bool = False
    can_dive: bool = False
    can_dig: bool = False
    score: int = 10
    tip: str = ""


def _build_zombies() -> dict[str, ZombieSpec]:
    raw_zombies = load_game_data().get("zombies", {})
    text_zombies = load_texts().get("zombies", {})
    registry: dict[str, ZombieSpec] = {}
    for zid, cfg in raw_zombies.items():
        t_cfg = text_zombies.get(zid, {})
        registry[zid] = ZombieSpec(
            id=zid,
            name=t_cfg.get("name", zid),
            max_hp=float(cfg["max_hp"]),
            speed=float(cfg["speed"]),
            damage=float(cfg["damage"]),
            is_water=bool(cfg.get("is_water", False)),
            shield_hp=float(cfg.get("shield_hp", 0.0)),
            shield_type=cfg.get("shield_type"),
            can_vault=bool(cfg.get("can_vault", False)),
            can_dive=bool(cfg.get("can_dive", False)),
            can_dig=bool(cfg.get("can_dig", False)),
            score=int(cfg.get("score", 10)),
            tip=t_cfg.get("tip", ""),
        )
    return registry


ZOMBIES: dict[str, ZombieSpec] = _build_zombies()
