from __future__ import annotations

import os
import shutil
from pathlib import Path

from build_files.template.nsis_script import create_nsis_script
from build_files.utils.paths import BUILD_FILES, DIST, ROOT, get_icon_file, get_license_file, get_version_file
from build_files.utils.readme import get_readme_file
from build_files.windows.signing import sign_windows_executable


def _resolve_candidate(path: str) -> Path:
    candidate = BUILD_FILES / path
    if candidate.exists():
        return candidate
    return ROOT / path


def setup_windows_installer(version_data: dict, app_name: str, company_name: str, onefile: bool = False) -> bool:
    installer_dir = os.path.join("dist", "installer")
    os.makedirs(installer_dir, exist_ok=True)
    exe_folder = os.path.join("dist", app_name)

    # Do not copy README from project root into the build_files submodule.
    # `get_readme_file()` will prefer root README when reading documentation.

    # If a folder exists (normal non-onefile build), sign all exes inside it.
    try:
        if os.path.exists(exe_folder) and os.path.isdir(exe_folder):
            for exe_path in Path(exe_folder).rglob("*.exe"):
                try:
                    print(f"Signing built executable before staging: {exe_path}")
                    sign_windows_executable(Path(exe_path))
                except Exception as exc:
                    print(f"Warning: signing failed for {exe_path}: {exc}")
        else:
            # Onefile: look for an exe in dist root matching the app name
            dist_root = Path("dist")
            candidate = dist_root / f"{app_name}.exe"
            if candidate.exists():
                try:
                    print(f"Signing onefile executable before staging: {candidate}")
                    sign_windows_executable(candidate)
                except Exception as exc:
                    print(f"Warning: signing failed for {candidate}: {exc}")
    except Exception:
        pass

    app_target_dir = os.path.join(installer_dir, app_name)
    if os.path.exists(app_target_dir):
        shutil.rmtree(app_target_dir)

    # If the normal exe folder exists, copy it. Otherwise, if onefile exe exists,
    # stage that single exe into a new folder so installer tooling can work the same.
    if os.path.exists(exe_folder) and os.path.isdir(exe_folder):
        shutil.copytree(exe_folder, app_target_dir)
    else:
        # Try to find single exe in dist root
        dist_root = Path("dist")
        candidate = dist_root / f"{app_name}.exe"
        if candidate.exists():
            os.makedirs(app_target_dir, exist_ok=True)
            try:
                shutil.copy2(os.fspath(candidate), os.path.join(app_target_dir, candidate.name))
                print(f"Staged onefile executable into installer staging: {app_target_dir}/{candidate.name}")
            except Exception as exc:
                print(f"Failed to stage onefile executable: {exc}")
        else:
            # fallback: if nothing found, attempt to copy whatever folder exists (this will raise later)
            try:
                shutil.copytree(exe_folder, app_target_dir)
            except Exception as exc:
                print(f"Failed to copy exe folder for installer staging: {exc}")

    nested_build = os.path.join(app_target_dir, "build")
    if os.path.exists(nested_build):
        try:
            shutil.rmtree(nested_build, ignore_errors=True)
            print(f"Removed nested build folder from staging: {nested_build}")
        except Exception:
            pass
    for pyc in Path(app_target_dir).rglob("__pycache__"):
        try:
            shutil.rmtree(os.fspath(pyc), ignore_errors=True)
        except Exception:
            pass

    if (BUILD_FILES / "icon.ico").exists():
        shutil.copy2(os.fspath(BUILD_FILES / "icon.ico"), os.path.join(installer_dir, "icon.ico"))
    elif get_icon_file().exists():
        shutil.copy2(os.fspath(get_icon_file()), os.path.join(installer_dir, "icon.ico"))

    license_copied = False
    for candidate in (BUILD_FILES, ROOT):
        for pattern in ("LICENSE*", "EULA*", "license*", "eula*"):
            for path in Path(candidate).glob(pattern):
                try:
                    # copy license to installer root (for NSIS license page)
                    shutil.copy2(os.fspath(path), os.path.join(installer_dir, path.name))
                    # also copy license into the staged app folder so it's included in the portable bundle
                    try:
                        shutil.copy2(os.fspath(path), os.path.join(app_target_dir, path.name))
                    except Exception:
                        pass
                    print(f"Copied license/eula file: {path.name}")
                    license_copied = True
                except Exception:
                    pass
    if not license_copied:
        license_file = get_license_file()
        if license_file.exists():
            try:
                shutil.copy2(os.fspath(license_file), os.path.join(installer_dir, "LICENSE.txt"))
                try:
                    shutil.copy2(os.fspath(license_file), os.path.join(app_target_dir, license_file.name))
                except Exception:
                    pass
                print(f"Copied license file: {license_file.name}")
            except Exception:
                pass

    version_file = get_version_file()
    if version_file.exists():
        # include version.json inside the staged app folder, not the installer root
        try:
            shutil.copy2(os.fspath(version_file), os.path.join(app_target_dir, "version.json"))
        except Exception:
            pass

    readme = get_readme_file()
    if readme.exists():
        try:
            # include README inside the staged app folder for the portable bundle
            shutil.copy2(os.fspath(readme), os.path.join(app_target_dir, Path(readme).name))
            print(f"Copied README file into staged app: {Path(readme).name}")
        except Exception:
            pass

    include_files = version_data.get("include_files", []) or []
    include_folders = version_data.get("include_folders", []) or []

    for entry in include_files:
        if isinstance(entry, str):
            resolved = _resolve_candidate(entry)
            if resolved.exists():
                try:
                    shutil.copy2(os.fspath(resolved), os.path.join(app_target_dir, Path(resolved).name))
                    print(f"Copied extra file to installer staging: {resolved.name}")
                except Exception:
                    pass
        elif isinstance(entry, dict):
            path = entry.get("path")
            dest = entry.get("dest", "internal")
            if path and dest == "next":
                resolved = _resolve_candidate(path)
                if resolved.exists():
                    try:
                        shutil.copy2(os.fspath(resolved), os.path.join(app_target_dir, Path(resolved).name))
                        print(f"Copied extra file to installer staging: {resolved.name}")
                    except Exception:
                        pass

    for entry in include_folders:
        if isinstance(entry, str):
            resolved = _resolve_candidate(entry)
            if resolved.exists() and resolved.is_dir():
                target = os.path.join(app_target_dir, resolved.name)
                try:
                    if os.path.exists(target):
                        shutil.rmtree(target, ignore_errors=True)
                    shutil.copytree(os.fspath(resolved), target)
                    print(f"Copied extra folder to installer staging: {resolved.name}")
                except Exception:
                    pass
        elif isinstance(entry, dict):
            path = entry.get("path")
            dest = entry.get("dest", "next")
            if path and dest == "next":
                resolved = _resolve_candidate(path)
                if resolved.exists() and resolved.is_dir():
                    target = os.path.join(app_target_dir, resolved.name)
                    try:
                        if os.path.exists(target):
                            shutil.rmtree(target, ignore_errors=True)
                        shutil.copytree(os.fspath(resolved), target)
                        print(f"Copied extra folder to installer staging: {resolved.name}")
                    except Exception:
                        pass

    create_nsis_script(version_data, app_name, company_name, installer_dir)

    # Clean up NSIS script if it exists (script is only needed for compilation)
    try:
        nsi_path = os.path.join(installer_dir, "installer.nsi")
        if os.path.exists(nsi_path):
            try:
                os.remove(nsi_path)
                print(f"Removed temporary NSIS script: {nsi_path}")
            except Exception:
                pass
    except Exception:
        pass

    try:
        zip_base = f"Portable_{app_name}_{version_data.get('version', '0.0.0')}"
        installer_name = "installer"
        zip_path = Path(DIST) / installer_name / zip_base
        staging_root = os.fspath(installer_dir)
        shutil.make_archive(os.fspath(zip_path), "zip", root_dir=staging_root, base_dir=app_name)
        print(f"Created portable ZIP from installer staging: {zip_path}.zip")
    except Exception as exc:
        print(f"Failed to create portable ZIP from staging: {exc}")

    try:
        if os.path.exists(exe_folder):
            shutil.rmtree(exe_folder, ignore_errors=True)
            print(f"Removed intermediate folder: {exe_folder}")
    except Exception as exc:
        print(f"Could not remove intermediate dist folder {exe_folder}: {exc}")

    # Remove any stray files from installer_dir so only the staged app folder,
    # installer exe(s) and portable zip remain.
    try:
        allowed_dirs = {app_name}
        for entry in Path(installer_dir).iterdir():
            name = entry.name
            if entry.is_dir():
                if name not in allowed_dirs:
                    try:
                        if entry.is_symlink():
                            entry.unlink()
                        else:
                            shutil.rmtree(entry, ignore_errors=True)
                        print(f"Removed stray directory from installer root: {entry}")
                    except Exception:
                        pass
            else:
                # keep exe matching <APP_NAME>_Setup*.exe and Portable_<APP_NAME>_*.zip
                if name.startswith(f"{app_name}_Setup") and name.lower().endswith(".exe"):
                    continue
                if name.startswith(f"Portable_{app_name}_") and name.lower().endswith(".zip"):
                    continue
                # remove anything else
                try:
                    entry.unlink()
                    print(f"Removed stray file from installer root: {entry}")
                except Exception:
                    pass
    except Exception:
        pass

    print(f"Windows installer files set up in {installer_dir}")
    return True
