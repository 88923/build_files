
import importlib
import os
import subprocess
import sys
from pathlib import Path


BUILD_FILES_REQUIREMENT = "build_files @ git+https://github.com/88923/build_files.git@main"


def load_build_main():
    module = importlib.import_module("build_files.build")
    return module.main


def get_venv_python(project_root: Path) -> Path:
    scripts_dir = "Scripts" if os.name == "nt" else "bin"
    python_name = "python.exe" if os.name == "nt" else "python"
    return project_root / ".venv" / scripts_dir / python_name


def ensure_project_venv(project_root: Path) -> Path:
    venv_python = get_venv_python(project_root)
    if venv_python.exists():
        return venv_python

    print("Creating project virtual environment in .venv...")
    subprocess.run([sys.executable, "-m", "venv", os.fspath(project_root / ".venv")], check=True)

    if not venv_python.exists():
        raise RuntimeError(
            f"Virtual environment was created but python executable was not found at:\n"
            f"  {venv_python}\n"
            f"  - The venv may be incomplete. Try deleting '.venv' and re-running."
        )

    return venv_python


def is_running_in_venv(venv_python: Path) -> bool:
    try:
        return Path(sys.executable).resolve() == venv_python.resolve()
    except Exception:
        return os.path.normcase(os.fspath(sys.executable)) == os.path.normcase(os.fspath(venv_python))


def ensure_build_files_requirement(project_root: Path) -> None:
    requirements_file = project_root / "requirements.txt"

    if not requirements_file.exists():
        requirements_file.write_text(BUILD_FILES_REQUIREMENT + "\n", encoding="utf-8")
        print("Created requirements.txt and added build_files dependency.")
        return

    content = requirements_file.read_text(encoding="utf-8")
    lines = [line.strip() for line in content.splitlines()]
    if BUILD_FILES_REQUIREMENT in lines:
        return

    needs_newline = bool(content) and not content.endswith(("\n", "\r"))
    with requirements_file.open("a", encoding="utf-8") as handle:
        if needs_newline:
            handle.write("\n")
        handle.write(BUILD_FILES_REQUIREMENT + "\n")
    print("Added build_files dependency to requirements.txt.")


def main() -> int:
    project_root = Path(__file__).resolve().parent
    script_path = Path(__file__).resolve()

    try:
        venv_python = ensure_project_venv(project_root)
    except FileNotFoundError as exc:
        print("[ERROR] Could not create project virtual environment '.venv'.")
        print(f"  Reason: {exc}")
        print("  - Make sure Python's venv module is available.")
        print("  - Try: pip install virtualenv")
        print("  - Or manually create the venv: python -m venv .venv")
        return 1
    except subprocess.CalledProcessError as exc:
        print("[ERROR] Failed to create virtual environment '.venv'.")
        print(f"  Command failed (exit {exc.returncode}): {exc}")
        print("  - Make sure you have write permissions in this folder.")
        print("  - On Windows, try running as Administrator.")
        print("  - Try creating the venv manually: python -m venv .venv")
        return 1
    except Exception as exc:
        print("[ERROR] Unexpected error while setting up virtual environment '.venv'.")
        print(f"  {exc}")
        print("  - Try creating the venv manually: python -m venv .venv")
        print("  - Then re-run this script.")
        return 1

    if not is_running_in_venv(venv_python):
        rerun_command = [os.fspath(venv_python), os.fspath(script_path), *sys.argv[1:]]
        result = subprocess.run(rerun_command)
        return int(result.returncode)

    os.environ.setdefault("BUILD_FILES_ROOT", os.fspath(project_root))
    os.chdir(project_root)
    ensure_build_files_requirement(project_root)

    sanitized_sys_path: list[str] = []
    for entry in sys.path:
        candidate = Path(entry or ".").resolve()
        if candidate != project_root:
            sanitized_sys_path.append(entry)
    sys.path[:] = sanitized_sys_path

    try:
        build_main = load_build_main()
    except ImportError as exc:
        print("[ERROR] Could not import the 'build_files' package.")
        print(f"  Reason: {exc}")
        print("  Attempting automatic installation...")
        install_command = [sys.executable, "-m", "pip", "install", BUILD_FILES_REQUIREMENT]
        try:
            subprocess.run(install_command, check=True)
            print("  Automatic installation succeeded.")
        except subprocess.CalledProcessError as install_exc:
            print("[ERROR] Automatic pip install failed.")
            print(f"  pip command failed (exit {install_exc.returncode})")
            print("  - Check your internet connection and try manually:")
            print(f"    {sys.executable} -m pip install \"{BUILD_FILES_REQUIREMENT}\"")
            print(f"  Original import error: {exc}")
            return 1
        except Exception as install_exc:
            print("[ERROR] Automatic pip install failed with an unexpected error.")
            print(f"  {install_exc}")
            print("  - Try installing manually:")
            print(f"    {sys.executable} -m pip install \"{BUILD_FILES_REQUIREMENT}\"")
            print(f"  Original import error: {exc}")
            return 1

        try:
            build_main = load_build_main()
        except ImportError as retry_exc:
            print("[ERROR] Could not import 'build_files' even after installation.")
            print(f"  Reason: {retry_exc}")
            print("  - The package may have installed but failed to load.")
            print("  - Try running manually:")
            print(f"    {sys.executable} -m pip install \"{BUILD_FILES_REQUIREMENT}\"")
            print(f"    {sys.executable} -c \"import build_files; print(build_files.__file__)\"")
            print("  - If that works, re-run this script.")
            return 1
        except Exception as retry_exc:
            print("[ERROR] Unexpected error after installation.")
            print(f"  {retry_exc}")
            print("  - Try running manually:")
            print(f"    {sys.executable} -m pip install \"{BUILD_FILES_REQUIREMENT}\"")
            return 1
    except Exception as exc:
        print("[ERROR] Unexpected error while loading the build module.")
        print(f"  {exc}")
        print("  - Check that the 'build_files' package is correctly installed.")
        return 1

    return int(build_main(sys.argv[1:]))


if __name__ == "__main__":
    raise SystemExit(main())
