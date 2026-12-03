# -*- coding: utf-8 -*-
"""Level and chapter specifications.
Loads all 6 chapters and 51 levels from `config/game_data.json` and `config/texts.json`.
"""

from dataclasses import dataclass
from domain.spec.field_layout import FieldLayout, LAND_LAYOUT, POOL_LAYOUT, ROOF_LAYOUT
from config.data_loader import load_game_data, load_texts


@dataclass(frozen=True)
class ChapterSpec:
    id: str
    name: str
    start_idx: int
    end_idx: int
    theme: str


@dataclass(frozen=True)
class LevelSpec:
    id: int
    name: str
    subtitle: str
    initial_sun: int
    zombie_count: int
    zombie_weights: dict[str, float]
    theme: str
    chapter: int = 0
    flag_waves: int = 2
    tombstone_count: int = 0
    has_fog: bool = False
    is_pool: bool = False
    is_roof: bool = False
    is_endless: bool = False

    @property
    def layout(self) -> FieldLayout:
        if self.is_pool:
            return POOL_LAYOUT
        if self.is_roof:
            return ROOF_LAYOUT
        return LAND_LAYOUT


def _build_chapters() -> list[ChapterSpec]:
    raw = load_game_data().get("chapters", [])
    t_chapters = load_texts().get("chapters", {})
    chapters: list[ChapterSpec] = []
    for cfg in raw:
        cid = str(cfg["id"])
        rng = cfg.get("range", [0, 0])
        chapters.append(
            ChapterSpec(
                id=cid,
                name=t_chapters.get(cid, cid),
                start_idx=int(rng[0]),
                end_idx=int(rng[1]),
                theme=str(cfg.get("theme", "day")),
            )
        )
    return chapters


def _build_levels() -> list[LevelSpec]:
    raw_levels = load_game_data().get("levels", [])
    text_levels = load_texts().get("levels", {})
    result: list[LevelSpec] = []
    for cfg in raw_levels:
        lid = int(cfg["id"])
        t_cfg = text_levels.get(str(lid), {})
        result.append(
            LevelSpec(
                id=lid,
                name=t_cfg.get("name", f"Level {lid + 1}"),
                subtitle=t_cfg.get("subtitle", ""),
                initial_sun=int(cfg["initial_sun"]),
                zombie_count=int(cfg["zombie_count"]),
                zombie_weights={k: float(v) for k, v in cfg.get("zombie_weights", {}).items()},
                theme=str(cfg.get("theme", "day")),
                chapter=int(cfg.get("chapter", 0)),
                flag_waves=int(cfg.get("flag_waves", 2)),
                tombstone_count=int(cfg.get("tombstone_count", 0)),
                has_fog=bool(cfg.get("has_fog", False)),
                is_pool=bool(cfg.get("is_pool", False)),
                is_roof=bool(cfg.get("is_roof", False)),
                is_endless=bool(cfg.get("is_endless", False)),
            )
        )
    return result


CHAPTERS: list[ChapterSpec] = _build_chapters()
LEVELS: list[LevelSpec] = _build_levels()
