"""Config loader — reads TOML config file."""

from __future__ import annotations

import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore


def load_config(path: str | Path = "config.toml") -> dict:
    """Load TOML config from path."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(
            f"Config not found: {p}. Copy config.example.toml -> config.toml"
        )
    with open(p, "rb") as f:
        return tomllib.load(f)
