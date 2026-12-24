# build_files

A small cross-platform Python build and packaging helper. It turns a Python
application into a PyInstaller executable and, on Windows, an NSIS installer
with optional code signing, mostly public because sometimes I build something when not signed in, so don't bother me if it does not work!

## Requirements

- Python 3.8+
- [PyInstaller](https://pyinstaller.org/) (installed by the `deps` step)
- [NSIS](https://nsis.sourceforge.io/) on `PATH` for compiling installers (Windows)
- `signtool` from the Windows SDK, only if you want code signing

## Quick start

Copy `run_in_root.py` into your project root and run it:

```powershell
python run_in_root.py all
```

Or install the package directly from Git:

```bash
pip install "build_files @ git+https://github.com/88923/build_files.git@main"
build-files all
```

The build reads `version.json` from your project root. If the file is missing,
a default one is generated on first run; edit it to match your app (product
name, entry script, icon, included files, signing settings, and so on).

## CLI

`build.py`, the `build-files` console script and `run_in_root.py` accept:

| Action    | Description                                                              |
| --------- | ------------------------------------------------------------------------ |
| `clean`   | Remove `build/`, `dist/` and stray generated files                       |
| `deps`    | Create `.venv` and install build dependencies                            |
| `version` | Create or bump `version.json`                                            |
| `build`   | Build with PyInstaller (onefile on Linux, spec build on Windows)         |
| `package` | Stage files and produce a Windows NSIS installer and portable zip        |
| `all`     | Run all steps (default)                                                  |

Flags: `--bump`, `--no-bump`, `--set-version X.Y.Z`, `--no-package`,
`--product`, `--company`, `--onefile`, `--console`.

## Layout

- `build.py` - CLI entry point
- `run_in_root.py` - standalone bootstrapper to copy into a project root
- `main_pipe/` - build flow and dependency setup
- `storage/` - `version.json` handling
- `template/` - NSIS and PyInstaller spec templates and builders
- `utils/` - path resolution, README lookup, default file bootstrap, command helpers
- `windows/` - Windows installer staging and code signing
- `linux_generic/` - compatibility stubs (Linux packaging is limited to PyInstaller `--onefile`)
- `nsis_template.nsi`, `spec_template.spec`, `icon.ico` - bundled assets

See [USAGE.txt](USAGE.txt) for the full `version.json` reference, code-signing
details and troubleshooting.

## License

Source-available, see [LICENSE](LICENSE). You may use and modify the tool for
free, including in commercial projects, but you may not sell or redistribute
the tool itself. Applications built with it are yours and may be licensed,
distributed and sold under any terms you choose.
