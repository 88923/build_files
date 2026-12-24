from __future__ import annotations

import json
import struct
from datetime import datetime
from pathlib import Path

from .paths import BUILD_FILES, ROOT


def _generate_default_ico(path: Path, size: int = 32) -> None:
    """Generate a plain 32-bit BGRA icon with a blue circle (stdlib only)."""
    # Pixel data (BGRA, bottom-up rows)
    cx = cy = size // 2
    radius = size // 2 - 2
    radius2 = radius * radius

    xor_rows: list[bytes] = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            dx = x - cx
            dy = (size - 1 - y) - cx  # bottom-up Y
            dist2 = dx * dx + dy * dy
            if dist2 <= radius2:
                # Blue fill (B=0xD9, G=0x90, R=0x4A, A=0xFF)
                row.extend((0xD9, 0x90, 0x4A, 0xFF))
            else:
                # Fully transparent
                row.extend((0, 0, 0, 0))
        xor_rows.append(bytes(row))

    xor_data = b"".join(xor_rows)

    # AND mask (1-bit, each row padded to 4 bytes)
    and_row_size = ((size + 31) // 32) * 4
    and_data = b"\x00" * (and_row_size * size)

    # BMP info header (40 bytes)
    bih = struct.pack(
        "<IiiHHIIiiII",
        40,              # biSize
        size,            # biWidth
        size * 2,        # biHeight (doubled for ICO: XOR + AND masks)
        1,               # biPlanes
        32,              # biBitCount
        0,               # biCompression (BI_RGB)
        0,               # biSizeImage
        0,               # biXPelsPerMeter
        0,               # biYPelsPerMeter
        0,               # biClrUsed
        0,               # biClrImportant
    )

    image_data = bih + xor_data + and_data

    # ICO directory
    offset = 6 + 16  # header + 1 directory entry
    directory = struct.pack(
        "<BBBBHHII",
        size if size < 256 else 0,  # width
        size if size < 256 else 0,  # height
        0,                           # colors
        0,                           # reserved
        1,                           # planes
        32,                          # bits per pixel
        len(image_data),             # image size
        offset,                      # image offset
    )

    header = struct.pack("<HHH", 0, 1, 1)  # reserved, type=icon, count=1

    path.write_bytes(header + directory + image_data)
    print(f"Created default: {path} ({size}x{size})")


def ensure_build_files_defaults() -> None:
    """Create default README, LICENSE, icon and version.json in the project root if missing."""
    BUILD_FILES.mkdir(parents=True, exist_ok=True)

    # README
    readme = ROOT / "README.txt"
    if not readme.exists():
        try:
            readme.write_text(
                "Project README\n\nThis project uses the build_files helper to produce distributable executables and installers.\n",
                encoding="utf-8",
            )
            print(f"Created default: {readme}")
        except Exception:
            pass

    # LICENSE
    licensef = ROOT / "LICENSE.txt"
    if not licensef.exists():
        try:
            licensef.write_text(
                "Copyright (c) 2026 Your Name\n\nReplace this file with your own license.\n",
                encoding="utf-8",
            )
            print(f"Created default: {licensef}")
        except Exception:
            pass

    # icon.ico: generate a default if none exists in ROOT or BUILD_FILES
    if not (ROOT / "icon.ico").exists() and not (BUILD_FILES / "icon.ico").exists():
        try:
            _generate_default_ico(ROOT / "icon.ico", size=32)
        except Exception:
            pass

    # version.json with fields expected by build code
    versionf = ROOT / "version.json"
    if not versionf.exists():
        try:
            default = {
                "version": "1.0.0",
                "build_number": 0,
                "build_date": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                "author": {"name": "Your Name", "github": "https://github.com/your-username"},
                "product": "ExampleApp",
                "company": "Your Company",
                "copyright": "Copyright © 2024-2026 Your Name",
                "license": "Proprietary",
                "entry_script": "main.py",
                "include_files": [],
                "include_folders": [],
                "hiddenimports": [],
                "excludes": [],
                "file_associations": [],
                "extensions": [],
            }
            versionf.write_text(json.dumps(default, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Created default: {versionf}")
        except Exception:
            pass
