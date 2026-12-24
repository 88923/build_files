"""AppImage packaging stub (disabled; Linux builds are onefile-only)."""

from __future__ import annotations


def create_appimage(*args, **kwargs):  # type: ignore[no-untyped-def]
    raise RuntimeError("Linux packaging is disabled (AppImage not supported).")
