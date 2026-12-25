# -*- coding: utf-8 -*-
"""Country -> region mapping loaded from config/regions.json."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config"
_CACHE: dict[str, dict] = {}


def _load(config_dir: Path | str | None = None) -> dict:
    cfg = Path(config_dir or DEFAULT_CONFIG)
    key = str(cfg)
    if key not in _CACHE:
        _CACHE[key] = json.loads((cfg / "regions.json").read_text(encoding="utf-8"))
    return _CACHE[key]


def regions_list(config_dir: Path | str | None = None) -> list[dict]:
    return list(_load(config_dir).get("regions", []))


def region_labels(config_dir: Path | str | None = None) -> dict[str, str]:
    return {r["id"]: r["label"] for r in regions_list(config_dir)}


def region_for_country(country: str | None, config_dir: Path | str | None = None) -> str:
    code = str(country or "").strip().upper()
    data = _load(config_dir)
    return data.get("countries", {}).get(code, "international")


def resolve_region(country: str | None, override: str | None = None,
                   config_dir: Path | str | None = None) -> str:
    override = str(override or "").strip()
    if override:
        return override
    return region_for_country(country, config_dir)
