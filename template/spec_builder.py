from __future__ import annotations

import json
import os
import platform
import re
import tempfile
from pathlib import Path

from build_files.utils.paths import BUILD_FILES, ROOT, SPEC_TEMPLATE, get_icon_file, get_version_file
from build_files.utils.readme import get_readme_file


def _resolve_candidate(path: str) -> Path:
    candidate = BUILD_FILES / path
    if candidate.exists():
        return candidate
    return ROOT / path


def _quote_path(path: str) -> str:
    return str(path).replace("\\", "/").replace("'", "\\'")


def _folder_file_dest(root_folder: Path, file_path: Path) -> str:
    rel_parent = file_path.relative_to(root_folder).parent
    if rel_parent == Path("."):
        return root_folder.name
    return os.fspath(Path(root_folder.name) / rel_parent)


def create_spec_file(version_data: dict, app_name: str, console: bool = False) -> str:
    """Create a custom PyInstaller spec file and return its path."""
    version = version_data.get("version", "0.0.0")
    print(f"Creating custom spec file for version {version}...")

    is_windows = platform.system().lower() == "windows"
    strip_option = "False" if is_windows else "True"
    sep = "\\" if is_windows else "/"

    bf_icon = BUILD_FILES / "icon.ico"
    bf_version = BUILD_FILES / "version.json"
    datas: list[tuple[str, str]] = []

    readme = get_readme_file()
    if readme.exists():
        datas.append((readme.as_posix(), "."))
    if bf_icon.exists():
        datas.append((bf_icon.as_posix(), "."))
        icon_rel = bf_icon.as_posix()
    else:
        ico = get_icon_file()
        icon_rel = ico.as_posix() if ico.exists() else "icon.ico"
        if ico.exists():
            datas.append((ico.as_posix(), "."))

    if bf_version.exists():
        datas.append((bf_version.as_posix(), "."))
    else:
        vf = get_version_file()
        if vf.exists():
            datas.append((vf.as_posix(), "."))

    include_files = version_data.get("include_files", []) or []
    include_folders = version_data.get("include_folders", []) or []

    for entry in include_files:
        if isinstance(entry, str):
            resolved = _resolve_candidate(entry)
            if resolved.exists():
                datas.append((resolved.as_posix(), "."))
        elif isinstance(entry, dict):
            path = entry.get("path")
            dest = entry.get("dest", "internal")
            if path and dest == "internal":
                resolved = _resolve_candidate(path)
                if resolved.exists():
                    datas.append((resolved.as_posix(), "."))

    for entry in include_folders:
        if isinstance(entry, str):
            resolved = _resolve_candidate(entry)
            if resolved.exists() and resolved.is_dir():
                for file_path in resolved.rglob("*"):
                    if file_path.is_file():
                        dst = _folder_file_dest(resolved, file_path)
                        datas.append((file_path.as_posix(), dst))
        elif isinstance(entry, dict):
            path = entry.get("path")
            dest = entry.get("dest", "next")
            if path and dest == "internal":
                resolved = _resolve_candidate(path)
                if resolved.exists() and resolved.is_dir():
                    for file_path in resolved.rglob("*"):
                        if file_path.is_file():
                            dst = _folder_file_dest(resolved, file_path)
                            datas.append((file_path.as_posix(), dst))

    datas_text = "[" + ", ".join(f"('{_quote_path(src)}', '{_quote_path(dst)}')" for src, dst in datas) + "]"

    entry_script = version_data.get("entry_script", "main.py").replace("{sep}", sep)
    if entry_script in ("main", "./main", "./main.py"):
        entry_script = "main.py"
    hidden_imports = version_data.get("hiddenimports", [])
    excludes = version_data.get("excludes", [])

    console_flag = "True" if console else "False"

    if SPEC_TEMPLATE.exists():
        tmpl = SPEC_TEMPLATE.read_text(encoding="utf-8")
        spec_content = tmpl.replace("{{APP_NAME}}", app_name)
        spec_content = spec_content.replace("{{APP_VERSION}}", version)
        spec_content = spec_content.replace("{{DATAS}}", datas_text)
        spec_content = spec_content.replace("{{ICON_FILE}}", icon_rel)
        spec_content = spec_content.replace("{{SEP}}", "/")
        spec_content = spec_content.replace("{{STRIP_OPTION}}", strip_option)
        spec_content = spec_content.replace("{{ENTRY_SCRIPT}}", entry_script)
        spec_content = spec_content.replace("{{HIDDEN_IMPORTS}}", json.dumps(hidden_imports))
        spec_content = spec_content.replace("{{EXCLUDES}}", json.dumps(excludes))
        # Normalize console flag in template if present
        spec_content = spec_content.replace("console=False", f"console={console_flag}")
        spec_content = spec_content.replace("console=True", f"console={console_flag}")
    else:
        spec_content = (
            "# -*- mode: python ; coding: utf-8 -*-\n\n"
            "block_cipher = None\n\n"
            "a = Analysis(['src{sep}main.py'], pathex=[], binaries=[], datas={datas}, hiddenimports=['PyQt6.QtCore','PyQt6.QtGui','PyQt6.QtWidgets'], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], win_no_prefer_redirects=False, win_private_assemblies=False, cipher=block_cipher, noarchive=False)\n"
            "pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)\n"
            f"exe = EXE(pyz, a.scripts, exclude_binaries=True, name='{{app_name}}', debug=False, bootloader_ignore_signals=False, strip={{strip_option}}, upx=True, console={console_flag}, icon='{{icon_file}}')\n"
            "coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip={strip_option}, upx=True, name='{app_name}')\n"
        )

    spec_content = spec_content.replace("{sep}", sep).replace("{datas}", datas_text).replace("{app_name}", app_name).replace("{strip_option}", strip_option).replace("{icon_file}", icon_rel)

    entry_script_override = version_data.get("entry_script")
    if entry_script_override:
        esp = entry_script_override.replace("{sep}", "/").lstrip("./")
        esp_path = Path(esp)
        if esp_path.is_absolute():
            main_script_abs = esp_path.as_posix()
        else:
            main_script_abs = Path(ROOT / esp).as_posix()
    else:
        if (ROOT / "main.py").exists():
            main_script_abs = (ROOT / "main.py").as_posix()
        elif (ROOT / "src" / "main.py").exists():
            main_script_abs = (ROOT / "src" / "main.py").as_posix()
        else:
            main_script_abs = (ROOT / "src" / "main.py").as_posix()

    try:
        script_list_pattern = re.compile(r"(a\s*=\s*Analysis\(\s*\[)(?P<scripts>.*?)(\]\s*,)", re.DOTALL)

        def _replace_scripts(match: re.Match) -> str:
            prefix = match.group(1)
            suffix = match.group(3)
            return prefix + f"'{main_script_abs}'" + suffix

        spec_content, nsubs = script_list_pattern.subn(_replace_scripts, spec_content, count=1)
        if nsubs == 0:
            script_pattern = re.compile(r"(?P<quote>['\"])?(?:\./)?src[\\/]+main\.py(?P=quote)?")

            def _repl_script(match: re.Match) -> str:
                quote = match.group("quote") or "'"
                return f"{quote}{main_script_abs}{quote}"

            spec_content = script_pattern.sub(_repl_script, spec_content)
    except Exception:
        try:
            spec_content = spec_content.replace(entry_script, f"'{main_script_abs}'")
        except Exception:
            pass

    pathex_pattern = re.compile(r"pathex\s*=\s*\[\s*\]")
    spec_content = pathex_pattern.sub(f"pathex=['{Path(ROOT).as_posix()}']", spec_content)

    temp_spec = tempfile.NamedTemporaryFile(mode="w", suffix=".spec", delete=False, encoding="utf-8")
    temp_spec.write(spec_content)
    temp_spec.flush()
    temp_spec.close()
    spec_tmp_path = Path(temp_spec.name)
    print(f"Wrote temporary spec file: {spec_tmp_path}")
    return os.fspath(spec_tmp_path)
