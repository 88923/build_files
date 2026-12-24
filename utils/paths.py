from __future__ import annotations

import os
from pathlib import Path

# Path of the package/module itself (template assets live here).
BUILD_FILES = Path(__file__).resolve().parent.parent

# Choose target project root.
# Priority:
# 1) explicit override via env var BUILD_FILES_ROOT
# 2) vendored mode: parent of build_files when a local version.json exists there
# 3) current working directory (pip-installed mode)
_override_root = os.environ.get("BUILD_FILES_ROOT", "").strip()
if _override_root:
    ROOT = Path(_override_root).expanduser().resolve()
else:
    _candidate = BUILD_FILES.parent
    if (_candidate / "version.json").exists() and _candidate != BUILD_FILES:
        ROOT = _candidate
    else:
        ROOT = Path.cwd().resolve()

SRC = ROOT / "src"
DIST = ROOT / "dist"
BUILD_DIR = ROOT / "build"
VERSION_FILE = ROOT / "version.json"
ICON_FILE = ROOT / "icon.ico"
LICENSE_FILE = ROOT / "LICENSE.txt"

NSIS_TEMPLATE = BUILD_FILES / "nsis_template.nsi"
SPEC_TEMPLATE = BUILD_FILES / "spec_template.spec"


def get_version_file() -> Path:
    """Return preferred version.json (prioritize build_files/version.json)."""
    # Prefer project root version.json so builds and CI can control version centrally.
    root_v = VERSION_FILE
    bf = BUILD_FILES / "version.json"
    return root_v if root_v.exists() else (bf if bf.exists() else root_v)


def get_icon_file() -> Path:
    """Return preferred icon file (prioritize build_files/icon.ico)."""
    # Prefer project root icon.ico
    root_i = ICON_FILE
    bf = BUILD_FILES / "icon.ico"
    return root_i if root_i.exists() else (bf if bf.exists() else root_i)


def get_license_file() -> Path:
    """Return preferred license file (prioritize build_files/LICENSE.txt)."""
    # Prefer project root LICENSE.txt
    root_l = LICENSE_FILE
    bf = BUILD_FILES / "LICENSE.txt"
    return root_l if root_l.exists() else (bf if bf.exists() else root_l)
