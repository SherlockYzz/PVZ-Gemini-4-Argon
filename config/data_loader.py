# -*- coding: utf-8 -*-
"""统一配置文件与游戏文本加载中心。

将所有游戏数值（植物、僵尸、关卡、奖励、全局平衡系数）与所有展示文本（UI、提示、战斗飘字）
完全收敛到 `config/game_data.json` 与 `config/texts.json` 两个外部文件中，
实现代码逻辑与策划数据、交互文本的彻底解耦。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

CONFIG_DIR: Path = Path(__file__).resolve().parent
GAME_DATA_FILE: Path = CONFIG_DIR / "game_data.json"
TEXTS_FILE: Path = CONFIG_DIR / "texts.json"


@lru_cache(maxsize=1)
def load_game_data() -> dict[str, Any]:
    """加载并缓存 `config/game_data.json` 全量数值配置。"""
    with open(GAME_DATA_FILE, "r", encoding="utf-8-sig") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def load_texts() -> dict[str, Any]:
    """加载并缓存 `config/texts.json` 全量游戏文本字典。"""
    with open(TEXTS_FILE, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def reload_configs() -> None:
    """清除缓存并支持热重载外部配置与文本文件。"""
    load_game_data.cache_clear()
    load_texts.cache_clear()


def get_balance(section: str, key: str, default: Any = None) -> Any:
    """按分区与键名读取全局数值平衡参数。"""
    data = load_game_data()
    return data.get("balance", {}).get(section, {}).get(key, default)


def get_text(key_path: str, default: str = "", **kwargs: Any) -> str:
    """按点号分隔路径获取文本条目，并可选执行格式化参数填充。"""
    node: Any = load_texts()
    for part in key_path.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            node = default
            break
    text = node if isinstance(node, str) else default
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


t = get_text
