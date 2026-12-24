"""Linux packaging tool stubs (disabled; kept for backward compatibility)."""

from __future__ import annotations


def ensure_linux_tools(*args, **kwargs):  # type: ignore[no-untyped-def]
    raise RuntimeError("Linux packaging is disabled (no external tools will be fetched).")


def ensure_dpkg_deb(*args, **kwargs):  # type: ignore[no-untyped-def]
    raise RuntimeError("Linux packaging is disabled (dpkg-deb checks are disabled).")
