from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from build_files.utils.paths import BUILD_FILES, NSIS_TEMPLATE, get_icon_file
from build_files.windows.signing import sign_windows_executable


def _sanitize_key(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value)


def create_nsis_script(version_data: dict, app_name: str, company_name: str, installer_dir: str | Path) -> None:
    """Create NSIS installer script and attempt compilation if makensis is present."""
    installer_dir = os.fspath(installer_dir)
    if NSIS_TEMPLATE.exists():
        tmpl = NSIS_TEMPLATE.read_text(encoding="utf-8")

        icon_path = BUILD_FILES / "icon.ico"
        if icon_path.exists():
            icon_rel = os.fspath(Path(icon_path).name)
        else:
            icon_rel = os.fspath(get_icon_file().name) if get_icon_file().exists() else "icon.ico"

        uninstall_key = f"{_sanitize_key(company_name)}.{_sanitize_key(app_name)}"

        exts = version_data.get("file_associations") or version_data.get("extensions") or []
        norm_exts: list[str] = []
        for ext in exts:
            cleaned = str(ext).strip()
            if not cleaned:
                continue
            if not cleaned.startswith("."):
                cleaned = "." + cleaned
            if cleaned not in norm_exts:
                norm_exts.append(cleaned)

        if not norm_exts:
            file_exts_label = ""
            file_assoc_write_sys = ""
            file_assoc_write_user = ""
            file_assoc_delete = ""
            file_assoc_section = ""
        else:
            file_exts_label = ",".join(norm_exts)
            write_sys_blocks: list[str] = []
            write_user_blocks: list[str] = []
            delete_blocks: list[str] = []
            for ext in norm_exts:
                assoc = f"{app_name}.File"
                write_sys_blocks.append(f"WriteRegStr HKCR \"{ext}\" \"\" \"{assoc}" + "\"")
                write_sys_blocks.append(f"WriteRegStr HKCR \"{assoc}\" \"\" \"{app_name}" + "\"")
                write_sys_blocks.append(f"WriteRegStr HKCR \"{assoc}\\DefaultIcon\" \"\" \"$INSTDIR\\{app_name}.exe,0\"")
                write_sys_blocks.append(f"WriteRegStr HKCR \"{assoc}\\shell\\open\\command\" \"\" '\"$INSTDIR\\{app_name}.exe\" \"%1\"'")

                write_user_blocks.append(f"WriteRegStr HKCU \"Software\\Classes\\{ext}\" \"\" \"{assoc}" + "\"")
                write_user_blocks.append(f"WriteRegStr HKCU \"Software\\Classes\\{assoc}\" \"\" \"{app_name}" + "\"")
                write_user_blocks.append(f"WriteRegStr HKCU \"Software\\Classes\\{assoc}\\DefaultIcon\" \"\" \"$INSTDIR\\{app_name}.exe,0\"")
                write_user_blocks.append(f"WriteRegStr HKCU \"Software\\Classes\\{assoc}\\shell\\open\\command\" \"\" '\"$INSTDIR\\{app_name}.exe\" \"%1\"'")

                delete_blocks.append(f"DeleteRegKey HKCR \"{ext}\"")
                delete_blocks.append(f"DeleteRegKey HKCR \"{assoc}\"")
                delete_blocks.append(f"DeleteRegKey HKCU \"Software\\Classes\\{ext}\"")
                delete_blocks.append(f"DeleteRegKey HKCU \"Software\\Classes\\{assoc}\"")

            file_assoc_write_sys = "\n    ".join(write_sys_blocks)
            file_assoc_write_user = "\n    ".join(write_user_blocks)
            file_assoc_delete = "\n  ".join(delete_blocks)
            file_assoc_section = (
                "  ${NSD_CreateCheckbox} 10u 82u 100% 12u \"Associate "
                + file_exts_label
                + " files with "
                + app_name
                + "\"\n  Pop $FileAssocChecked\n  ${NSD_SetState} $FileAssocChecked 1\n"
            )

        nsis_content = tmpl.replace("{{APP_NAME}}", app_name)
        nsis_content = nsis_content.replace("{{APP_VERSION}}", version_data.get("version", "0.0.0"))
        nsis_content = nsis_content.replace("{{COMPANY_NAME}}", company_name)
        nsis_content = nsis_content.replace("{{COPYRIGHT}}", version_data.get("copyright", ""))
        nsis_content = nsis_content.replace("{{AUTHOR}}", version_data.get("author", {}).get("name", ""))
        nsis_content = nsis_content.replace("{{WEBSITE}}", version_data.get("author", {}).get("github", ""))
        nsis_content = nsis_content.replace("{ICON_FILE}", icon_rel)
        nsis_content = nsis_content.replace("{{UNINSTALL_KEY}}", uninstall_key)
        nsis_content = nsis_content.replace("{{FILE_EXTS}}", file_exts_label)
        nsis_content = nsis_content.replace("{{FILE_ASSOC_WRITE_SYS}}", file_assoc_write_sys)
        nsis_content = nsis_content.replace("{{FILE_ASSOC_WRITE_USER}}", file_assoc_write_user)
        nsis_content = nsis_content.replace("{{FILE_ASSOC_DELETE}}", file_assoc_delete)
        nsis_content = nsis_content.replace("{{FILE_ASSOC_SECTION}}", file_assoc_section)
    else:
        nsis_content = f"""Name \"{app_name}\"\nOutFile \"{app_name}_Setup.exe\"\nSection\n  SetOutPath $INSTDIR\nSectionEnd\n"""

    nsi_path = os.path.join(installer_dir, "installer.nsi")
    with open(nsi_path, "w", encoding="utf-8-sig") as handle:
        handle.write(nsis_content)
    print(f"Created NSIS installer script: {nsi_path}")

    makensis = shutil.which("makensis") or shutil.which(r"C:\\Program Files (x86)\\NSIS\\makensis.exe")
    if not makensis:
        print("makensis not found in PATH; skipping NSIS compilation. Place makensis in PATH to auto-compose installer.")
        return

    try:
        print(f"Compiling NSIS script with: {makensis} in {installer_dir}")
        subprocess.run([makensis, "installer.nsi"], cwd=installer_dir, check=True)
        print("NSIS compilation finished")
        try:
            produced_name = f"{app_name}_Setup.exe"
            produced_path = Path(installer_dir) / produced_name
            if produced_path.exists():
                version_suffix = version_data.get("version", "")
                new_name = f"{app_name}_Setup_{version_suffix}.exe" if version_suffix else produced_name
                new_path = Path(installer_dir) / new_name
                if new_path.exists():
                    try:
                        new_path.unlink()
                    except Exception:
                        pass
                produced_path.rename(new_path)
                print(f"Renamed installer to include version: {new_name}")
            for exe in Path(installer_dir).glob("*.exe"):
                try:
                    sign_windows_executable(exe)
                except Exception as error:
                    print(f"Signing failed for {exe}: {error}")
        except Exception as exc:
            print(f"Post-NSIS processing failed: {exc}")
    except subprocess.CalledProcessError as exc:
        print(f"NSIS compilation failed: {exc}")
