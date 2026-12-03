# -*- coding: utf-8 -*-
"""Artifact specifications and registry.
Loads artifact names and descriptions from `config/texts.json`.
"""

from dataclasses import dataclass
from config.data_loader import load_texts


@dataclass(frozen=True)
class ArtifactSpec:
    id: str
    name: str
    description: str
    icon_name: str = ""


def _build_artifacts() -> dict[str, ArtifactSpec]:
    text_arts = load_texts().get("artifacts", {})
    return {
        aid: ArtifactSpec(
            id=aid,
            name=cfg.get("name", aid),
            description=cfg.get("description", ""),
        )
        for aid, cfg in text_arts.items()
    }


ARTIFACTS: dict[str, ArtifactSpec] = _build_artifacts()
