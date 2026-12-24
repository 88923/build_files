from __future__ import annotations

import argparse
import platform
import subprocess
import sys
import traceback
from pathlib import Path

# Ensure local package modules are importable when run as a script
_CURRENT_DIR = Path(__file__).resolve().parent
_PACKAGE_PARENT = _CURRENT_DIR.parent
if str(_PACKAGE_PARENT) not in sys.path:
    sys.path.insert(0, str(_PACKAGE_PARENT))

# Ensure basic build_files assets exist before importing build helpers
try:
    from build_files.utils.bootstrap import ensure_build_files_defaults  # noqa: E402

    ensure_build_files_defaults()
except Exception as exc:
    # best-effort; continue even if defaults cannot be created
    print(f"  [INFO] Could not auto-generate default build assets: {exc}")
    print("  [INFO] This is non-fatal; the build will proceed with whatever files exist.")

try:
    from build_files.main_pipe.build_flow import (  # noqa: E402
        build_executable,
        clean_build,
        final_cleanup,
        install_dependencies,
        setup_installer,
    )
    from build_files.storage.versioning import (  # noqa: E402
        AUTO_BUMP,
        BUMP_ON_ACTIONS,
        read_should_ask,
        update_version,
    )
    from build_files.utils.app_info import get_app_names  # noqa: E402
    from build_files.utils.paths import ROOT  # noqa: E402
except Exception as exc:  # pragma: no cover - diagnostic branch
    print("Failed to import 'build_files' package or its submodules.")
    print("Exception:")
    traceback.print_exc()
    print("\nCurrent Python sys.path (checked in this process):")
    for p in sys.path:
        try:
            print(f" - {p}")
        except Exception:
            print(" - (unprintable path)")

    print("\nQuick troubleshooting steps:")
    print(" - Ensure you're running this script from the project root (where setup.py/pyproject.toml lives).")
    print(" - Install the package in editable/development mode from the repo root:")
    print("     pip install -e .")
    print(" - Or install normally: pip install .")
    print(" - Verify installation and location by running:")
    print("     python -c \"import build_files; print(build_files.__file__)\"")
    print(" - If using a virtualenv/.venv, ensure it's activated and that PyInstaller and requirements are installed into it.")
    print(" - If you expect the local source to be importable without installation, ensure the parent directory of the project is on PYTHONPATH or that the script is executed from the project parent directory.")
    raise SystemExit(1)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Cross-platform build script for Python applications")
    parser.add_argument(
        "action",
        nargs="?",
        default="all",
        choices=["all", "clean", "deps", "version", "build", "package"],
        help="Which step to run",
    )
    parser.add_argument("--bump", action="store_true", help="Bump patch version")
    parser.add_argument("--no-bump", action="store_true", help="Do not bump version even if auto bump is enabled")
    parser.add_argument("--set-version", dest="set_version", help="Set explicit semantic version (e.g., 1.2.3)")
    parser.add_argument("--no-package", action="store_true", help="Skip packaging even in 'all'")
    parser.add_argument("--product", help="Override product/app name (default from version.json or 'ExampleApp')")
    parser.add_argument("--company", help="Override company name for shortcuts (default from version.json or 'Your Company')")
    parser.add_argument("--onefile", action="store_true", help="Use PyInstaller --onefile on Windows")
    parser.add_argument("--console", action="store_true", help="Build with a console (PyInstaller --console). By default builds are windowed.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    current_platform = platform.system().lower()
    print(f"Detected platform: {current_platform}")

    try:
        if args.action in ("all", "clean"):
            clean_build()
            if args.action == "clean":
                return 0

        if args.action in ("all", "deps"):
            install_dependencies()
            if args.action == "deps":
                return 0

        if args.action in ("all", "version", "build", "package"):
            should_bump = False
            if args.bump:
                should_bump = True
            elif AUTO_BUMP and args.action in BUMP_ON_ACTIONS:
                should_bump = True

            if args.no_bump:
                should_bump = False

            try:
                if read_should_ask({}) and should_bump and not args.bump:
                    response = input("Should I bump the patch version? [y/N]: ").strip().lower()
                    if response not in ("y", "yes"):
                        should_bump = False
            except Exception:
                pass

            version_data = update_version(bump=should_bump, set_version=args.set_version)
        else:
            version_data = update_version(False)

        app_name, company_name = get_app_names(version_data, args.product, args.company)

        if args.action in ("all", "build"):
            if not build_executable(version_data, app_name, args.onefile, args.console):
                return 1
            if args.action == "build":
                return 0

        if not args.no_package and args.action in ("all", "package"):
            setup_installer(version_data, app_name, company_name, args.onefile)

        final_cleanup()

        print("\n=== Build Summary ===")
        print(f"Version: {version_data['version']} (Build {version_data['build_number']})")
        print(f"Build Date: {version_data['build_date']}")
        exe_name = f"{app_name}"
        print(f"Executable folder: dist/{exe_name}")
        if current_platform == "windows":
            print("Installer files: dist/installer/")
        elif current_platform == "linux":
            print("Linux output:")
            print(f"- Onefile binary: dist/{app_name}")
        print("\nBuild completed.")
        return 0
    except ImportError as exc:
        print(f"\n[BUILD ERROR] A required module could not be imported: {exc}")
        print("  - Make sure all dependencies are installed:")
        print("    pip install -r requirements.txt")
        print("  - If using a venv, ensure it's activated or use run_in_root.py")
        return 1
    except FileNotFoundError as exc:
        print(f"\n[BUILD ERROR] File not found: {exc}")
        print("  - Check that the path exists and is spelled correctly.")
        print("  - If referencing files in version.json (entry_script, include_files, etc.),")
        print("    make sure the paths are relative to your project root.")
        print("  - Run from your project root directory.")
        return 1
    except subprocess.CalledProcessError as exc:
        print(f"\n[BUILD ERROR] A subprocess command failed with exit code {exc.returncode}:")
        print(f"  Command: {' '.join(exc.cmd) if hasattr(exc, 'cmd') else '(see above)'}")
        print("  - Check the output above for details from the failing tool (PyInstaller, signtool, makensis, etc.).")
        print("  - Common fixes: install missing tools, fix syntax errors in your code, check entry_script path.")
        return 1
    except PermissionError as exc:
        print(f"\n[BUILD ERROR] Permission denied: {exc}")
        print("  - Run your terminal as Administrator on Windows.")
        print("  - Check that your project folder is not read-only.")
        print("  - If signing, ensure the certificate is accessible.")
        return 1
    except Exception as exc:
        print(f"\n[BUILD ERROR] Unexpected error: {exc}")
        print("  - This is an unhandled error. The traceback above shows the exact location.")
        print("  - Check version.json syntax (valid JSON?), entry_script path, and file references.")
        print("  - Run a single step (e.g. `python build.py build`) to isolate the problem.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
