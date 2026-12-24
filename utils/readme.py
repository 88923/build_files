from __future__ import annotations

import os
import shutil
from pathlib import Path

from .paths import BUILD_FILES, ROOT


def get_readme_file() -> Path:
    """Return the project root README if present, otherwise the bundled copy."""
    candidates = [
        ROOT / "README.txt",
        ROOT / "README.md",
        BUILD_FILES / "README.txt",
        BUILD_FILES / "README.md",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return BUILD_FILES / "README.md"


def sync_readme_from_root() -> None:
    """Kept for backward compatibility; README is never copied into build_files."""
    return
