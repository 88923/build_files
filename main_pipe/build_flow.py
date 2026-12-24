from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from build_files.template.spec_builder import create_spec_file
from build_files.utils.command import run
from build_files.utils.paths import BUILD_DIR, BUILD_FILES, DIST, ROOT, get_icon_file, get_version_file
from build_files.utils.readme import get_readme_file
from build_files.windows.installer import setup_windows_installer
from build_files.windows.signing import sign_windows_executable


def clean_build() -> None:
    print("Cleaning previous build artifacts...")

    def _safe_remove_dir(path: Path) -> None:
        try:
            if BUILD_FILES in path.resolve().parents or path.resolve() == BUILD_FILES.resolve():
                print(f"Skipping removal of build_files content: {path}")
                return
        except Exception:
            pass
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
            print(f"Removed {path}")

    for folder in (BUILD_DIR, DIST, ROOT / "__pycache__"):
        _safe_remove_dir(folder)

    for spec_file in ROOT.glob("*.spec"):
        try:
            if BUILD_FILES in spec_file.resolve().parents:
                print(f"Skipping spec removal inside build_files: {spec_file}")
                continue
            spec_file.unlink()
            print(f"Removed {spec_file.name}")
        except Exception:
            pass

    for stray in (ROOT / "installer.nsi", ROOT / "control"):
        try:
            if BUILD_FILES in stray.resolve().parents:
                print(f"Skipping removal of file in build_files: {stray}")
                continue
        except Exception:
            pass
        if stray.exists():
            try:
                stray.unlink()
                print(f"Removed {stray.name}")
            except Exception:
                pass


def install_dependencies() -> None:
    req = ROOT / "requirements.txt"
    venv_path = ROOT / ".venv"
    system_python = Path(os.sys.executable)

    # Ensure venv support. If stdlib venv is missing, try to install virtualenv.
    have_venv_module = True
    try:
        subprocess.run([os.fspath(system_python), "-c", "import venv"], check=True)
    except subprocess.CalledProcessError:
        have_venv_module = False

    used_virtualenv = False
    if not have_venv_module:
        print("`venv` module not available; installing 'virtualenv' via pip into user site")
        try:
            run([os.fspath(system_python), "-m", "pip", "install", "--user", "virtualenv"])  # type: ignore[arg-type]
            subprocess.run([os.fspath(system_python), "-c", "import virtualenv"], check=True)
            used_virtualenv = True
        except Exception as exc:  # pragma: no cover - best-effort
            print(f"Failed to install virtualenv: {exc}")

    # Create .venv if missing
    if not venv_path.exists() and (have_venv_module or used_virtualenv):
        print(f"Creating virtual environment at: {venv_path}")
        try:
            if have_venv_module:
                subprocess.run([os.fspath(system_python), "-m", "venv", os.fspath(venv_path)], check=True)
            else:
                subprocess.run([os.fspath(system_python), "-m", "virtualenv", os.fspath(venv_path)], check=True)
            print("Virtual environment created.")
        except subprocess.CalledProcessError as exc:
            print(f"Failed to create virtual environment: {exc}")
    else:
        if venv_path.exists():
            print(f"Using existing virtual environment at: {venv_path}")
        else:
            print("No virtual environment created; proceeding to install into current environment")

    # Determine which python to use for installing project deps
    if venv_path.exists():
        if platform.system().lower() == "windows":
            venv_python = venv_path / "Scripts" / "python.exe"
        else:
            venv_python = venv_path / "bin" / "python"
        venv_python_str = os.fspath(venv_python)

        # Upgrade packaging tools and install essential build tools
        run([venv_python_str, "-m", "pip", "install", "--upgrade", "pip", "setuptools", "wheel"])
        run([venv_python_str, "-m", "pip", "install", "pyinstaller"])  # ensure pyinstaller is available

        if req.exists():
            run([venv_python_str, "-m", "pip", "install", "-r", os.fspath(req)])
            print("Installed dependencies into .venv from requirements.txt")
        else:
            print("requirements.txt not found, skipping dependency installation into .venv")
    else:
        # Fallback: install into the current interpreter environment
        if req.exists():
            run([os.fspath(system_python), "-m", "pip", "install", "-r", os.fspath(req)])
            print("Installed dependencies from requirements.txt into system environment")
        else:
            print("requirements.txt not found, skipping dependency installation")

        # Ensure PyInstaller is available in the system environment as a fallback
        try:
            subprocess.run([os.fspath(system_python), "-m", "pip", "show", "pyinstaller"], check=True, stdout=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            print("PyInstaller not found in system environment; installing PyInstaller")
            try:
                run([os.fspath(system_python), "-m", "pip", "install", "pyinstaller"])  # type: ignore[arg-type]
                print("Installed PyInstaller into system environment")
            except Exception as exc:  # pragma: no cover - best-effort
                print(f"Failed to install PyInstaller in system environment: {exc}")

    # Linux packaging is intentionally disabled (build-only onefile)


def build_executable(version_data: dict, app_name: str, onefile: bool = False, console: bool = False) -> bool:
    """Build executable using a simple onefile flow on Linux and spec on Windows.

    If `onefile` is True on Windows, use PyInstaller `--onefile` like on Linux.
    """
    print(f"Building executable (app name: {app_name})...")
    spec_file = None
    os.environ["PYINSTALLER_NO_HIDE_CONSOLE"] = "1"

    current_platform = platform.system().lower()
    # Prefer using a project .venv python if present so installed tools (PyInstaller) are used
    venv_path = ROOT / ".venv"
    if venv_path.exists():
        if current_platform == "windows":
            python_exec = venv_path / "Scripts" / "python.exe"
        else:
            python_exec = venv_path / "bin" / "python"
        python_exe_str = os.fspath(python_exec)
        print(f"Using .venv python for build: {python_exe_str}")
    else:
        python_exe_str = os.fspath(Path(os.sys.executable))
    try:
        if current_platform == "linux" or (current_platform == "windows" and onefile):
            add_data_args: list[str] = []
            sep = ":" if current_platform == "linux" else ";"
            icon_arg = None
            bf_icon = BUILD_FILES / "icon.ico"
            if bf_icon.exists():
                icon_arg = bf_icon.as_posix()
                add_data_args.append(f"{bf_icon.as_posix()}{sep}.")
            else:
                ico = get_icon_file()
                if ico.exists():
                    icon_arg = ico.as_posix()
                    add_data_args.append(f"{ico.as_posix()}{sep}.")

            vf = get_version_file()
            if vf.exists():
                add_data_args.append(f"{vf.as_posix()}{sep}.")

            readme = get_readme_file()
            if readme.exists():
                add_data_args.append(f"{readme.as_posix()}{sep}.")

            cmd: list[str] = [python_exe_str, "-m", "PyInstaller", "--clean", "--noconfirm", "--onefile", "--name", app_name]
            # Control console/windowed mode
            if console:
                cmd += ["--console"]
            else:
                cmd += ["--windowed"]
            for data_arg in add_data_args:
                cmd += ["--add-data", data_arg]
            if icon_arg:
                cmd += ["--icon", icon_arg]

            entry_script = version_data.get("entry_script", "main.py").replace("{sep}", "/")
            entry_script = entry_script.lstrip("./")
            entry_path = Path(entry_script)
            if entry_path.is_absolute():
                main_script = entry_path.as_posix()
            else:
                main_script = Path(ROOT / entry_script).as_posix()
            cmd.append(main_script)

            print("Running PyInstaller (onefile):", " ".join(cmd))
            subprocess.run(cmd, check=True)
            print(f"Successfully built onefile executable: dist/{app_name}")
            if current_platform == "windows":
                try:
                    for exe in Path(DIST).rglob("*.exe"):
                        try:
                            sign_windows_executable(exe)
                        except Exception as exc:
                            print(f"Signing failed for {exe}: {exc}")
                except Exception:
                    pass
            success = True
        else:
            spec_file = create_spec_file(version_data, app_name, console=console)
            command = [python_exe_str, "-m", "PyInstaller", "--clean", "--noconfirm", spec_file]
            subprocess.run(command, check=True)
            print(f"Successfully built executable: dist/{app_name}")
            if current_platform == "windows":
                try:
                    for exe in Path(DIST).rglob("*.exe"):
                        try:
                            sign_windows_executable(exe)
                        except Exception as exc:
                            print(f"Signing failed for {exe}: {exc}")
                except Exception:
                    pass
            success = True
    except subprocess.CalledProcessError as exc:
        print(f"Error building executable: {exc}")
        success = False
    finally:
        try:
            if spec_file:
                spec_path = Path(spec_file)
                tmpdir = Path(tempfile.gettempdir())
                if spec_path.exists() and tmpdir in spec_path.parents:
                    spec_path.unlink()
                    print(f"Removed temporary spec file: {spec_path}")
        except Exception:
            pass
    return bool(success)


def setup_installer(
    version_data: dict,
    app_name: str,
    company_name: str,
    onefile: bool = False,
) -> bool:
    version = version_data.get("version", "0.0.0")
    print("Setting up installer files...")

    current_platform = platform.system().lower()
    if current_platform == "windows":
        return setup_windows_installer(version_data, app_name, company_name, onefile)

    if current_platform == "linux":
        # Intentionally disabled: Linux should only produce the PyInstaller onefile
        # binary at dist/<app_name> for now.
        print("Linux packaging disabled: only building PyInstaller --onefile output.")
        return True

    print(f"Packaging not configured for platform: {current_platform}")
    return False


def final_cleanup() -> None:
    print("Performing final cleanup...")
    for spec_file in ROOT.glob("*.spec"):
        try:
            if BUILD_FILES in spec_file.resolve().parents:
                print(f"Skipping spec removal inside build_files: {spec_file}")
                continue
            spec_file.unlink()
            print(f"Removed {spec_file.name}")
        except Exception:
            print(f"Warning: Could not remove {spec_file.name}")
    if platform.system().lower() == "windows":
        installer_path = ROOT / "installer.nsi"
        try:
            if BUILD_FILES in installer_path.resolve().parents:
                print(f"Skipping installer.nsi removal inside build_files: {installer_path}")
            else:
                if installer_path.exists():
                    try:
                        installer_path.unlink()
                        print("Removed installer.nsi from root directory")
                    except Exception:
                        print("Warning: Could not remove installer.nsi")
        except Exception:
            pass
    if BUILD_DIR.exists():
        try:
            shutil.rmtree(BUILD_DIR)
            print("Removed build directory")
        except Exception:
            print("Warning: Could not remove build directory")
