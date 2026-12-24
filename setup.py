from pathlib import Path
import re

from setuptools import setup


ROOT = Path(__file__).resolve().parent
README = ROOT / "README.md"

PACKAGES = [
    "build_files",
    "build_files.linux_generic",
    "build_files.main_pipe",
    "build_files.storage",
    "build_files.template",
    "build_files.utils",
    "build_files.windows",
]


def pull_version():
    version_file = ROOT / "pyproject.toml"
    if version_file.exists():
        with version_file.open() as f:
            for line in f:
                m = re.match(r'^\s*version\s*=\s*["\']?\s*([^"\']+)\s*["\']?', line)
                if m:
                    return m.group(1).strip()
    return "0.0.0"


def pull_short_description():
    return "Build and packaging utilities for Python applications, including PyInstaller-based executables and NSIS installers."


def pull_long_description():
    if README.exists():
        return README.read_text(encoding="utf-8")
    return pull_short_description()


setup(
    name="build_files",
    version=pull_version(),
    description=pull_short_description(),
    long_description=pull_long_description(),
    long_description_content_type="text/markdown",
    packages=PACKAGES,
    package_dir={"build_files": "."},
    include_package_data=True,
    package_data={
        "build_files": [
            "README.md",
            "USAGE.txt",
            "nsis_template.nsi",
            "spec_template.spec",
        ],
    },
    entry_points={
        "console_scripts": [
            "build-files=build_files.build:main",
        ]
    },
)
