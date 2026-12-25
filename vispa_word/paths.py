"""Project path helpers."""

from __future__ import annotations

import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def language_root() -> Path:
    return project_root() / "assets" / "language"


def icon_path() -> Path:
    ico = project_root() / "assets" / "icons" / "vispa_word.ico"
    if ico.is_file():
        return ico
    return project_root() / "assets" / "icons" / "vispa_word.png"
