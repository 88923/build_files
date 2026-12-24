from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from build_files.utils.paths import BUILD_FILES, ROOT, get_version_file


def sign_windows_executable(path: Path) -> bool:
    """Attempt to sign a Windows executable using signtool if available."""
    path = Path(path)
    signtool = shutil.which("signtool") or shutil.which(r"C:\\Program Files (x86)\\Windows Kits\\10\\App Certification Kit\\signtool.exe")
    if not signtool:
        print(f"signtool not found in PATH; cannot sign {path.name}")
        return False

    ts_url = os.environ.get("SIGN_TIMESTAMP_URL", "http://timestamp.digicert.com")

    def _ps(cmd: str) -> tuple[int, str, str]:
        full = ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd]
        proc = subprocess.run(full, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()

    try:
        vfile = get_version_file()
        meta = json.loads(vfile.read_text(encoding="utf-8")) if vfile.exists() else {}
    except Exception:
        meta = {}
    app = re.sub(r"[^A-Za-z0-9_.-]", "_", meta.get("product", path.stem))
    comp = re.sub(r"[^A-Za-z0-9_.-]", "_", meta.get("company", "Your Company"))
    email = meta.get("author", {}).get("email") or meta.get("email") or f"no-reply@{comp}.local"

    env_pfx = os.environ.get("SIGN_PFX")
    secrets_dir = BUILD_FILES / ".secrets"
    backup_pfx = secrets_dir / f"{app}_selfsign.pfx"
    pfx_to_use = Path(env_pfx) if env_pfx else (backup_pfx if backup_pfx.exists() else None)

    def _ensure_gitignore_has_secrets() -> None:
        try:
            gitignore = ROOT / ".gitignore"
            entry = "build_files/.secrets/"
            if gitignore.exists():
                content = gitignore.read_text(encoding="utf-8")
                if entry not in content:
                    with gitignore.open("a", encoding="utf-8") as handle:
                        if not content.endswith("\n"):
                            handle.write("\n")
                        handle.write(entry + "\n")
                    print(f"Appended '{entry}' to .gitignore")
            else:
                gitignore.write_text(entry + "\n", encoding="utf-8")
                print("Created .gitignore and added build_files/.secrets/")
        except Exception:
            pass

    if pfx_to_use:
        pfx_path = os.fspath(pfx_to_use)
        pfx_pass = os.environ.get("SIGN_PFX_PASS")
        if not pfx_pass:
            try:
                vfile2 = get_version_file()
                vmeta = json.loads(vfile2.read_text(encoding="utf-8")) if vfile2.exists() else {}
                pfx_pass = vmeta.get("signing", {}).get("password")
            except Exception:
                pfx_pass = None

        sign_args = [signtool, "sign"]
        if pfx_pass:
            sign_args += ["/f", pfx_path, "/p", pfx_pass]
        else:
            sign_args += ["/f", pfx_path]
        sign_args += ["/tr", ts_url, "/td", "sha256", "/fd", "sha256", os.fspath(path)]
        try:
            print(f"Signing {path.name} using PFX file {pfx_path}...")
            subprocess.run(sign_args, check=True)
            print(f"Signed {path.name} using PFX: {pfx_path}")
            return True
        except subprocess.CalledProcessError as exc:
            print(f"signtool signing with PFX failed: {exc}; falling back to store-based signing")

    friendly = f"Issued by {comp} issued to {app}"
    find_by_friendly = (
        "$ErrorActionPreference='SilentlyContinue';"
        f"(Get-ChildItem Cert:\\CurrentUser\\My | Where-Object {{ $_.FriendlyName -eq '{friendly}' }} | Select-Object -First 1 -ExpandProperty Thumbprint)"
    )
    rcf, outf, _ = _ps(find_by_friendly)
    thumb = outf.strip() if outf else ""

    if not thumb:
        subj_match = f"{comp}.{app}"
        find_by_subject = (
            "$ErrorActionPreference='SilentlyContinue';"
            f"(Get-ChildItem Cert:\\CurrentUser\\My | Where-Object {{ $_.Subject -like '*{subj_match}*' }} | Select-Object -First 1 -ExpandProperty Thumbprint)"
        )
        _, outs, _ = _ps(find_by_subject)
        thumb = outs.strip() if outs else ""

    if not thumb:
        find_cmd = (
            "$ErrorActionPreference='SilentlyContinue';"
            "Get-ChildItem Cert:\\CurrentUser\\My "
            "| Where-Object { $_.NotAfter -gt (Get-Date) -and $_.HasPrivateKey } "
            "| Where-Object { $_.EnhancedKeyUsageList | Where-Object { $_.Oid.Value -eq '1.3.6.1.5.5.7.3.3' } } "
            "| Sort-Object NotAfter -Descending | Select-Object -First 1 -ExpandProperty Thumbprint"
        )
        _, out, _ = _ps(find_cmd)
        thumb = out.strip() if out else ""

    if not thumb:
        print("No existing CodeSigning certificate found; creating self-signed cert...")
        try:
            secrets_dir.mkdir(parents=True, exist_ok=True)
            _ensure_gitignore_has_secrets()
        except Exception:
            pass
        subj = f"CN={comp}.{app}, E={email}, O={comp}, OU={app}"
        create_cmd = (
            "$ErrorActionPreference='Stop';"
            f"$cert = New-SelfSignedCertificate -Subject \"{subj}\" -Type CodeSigning -KeyAlgorithm RSA -KeyLength 2048 -HashAlgorithm SHA256 -CertStoreLocation Cert:\\CurrentUser\\My -FriendlyName \"{friendly}\" -NotAfter (Get-Date).AddYears(10) -KeyExportPolicy Exportable -KeySpec Signature;"
            "Write-Output $cert.Thumbprint"
        )
        rc2, out2, err2 = _ps(create_cmd)
        if rc2 != 0 or not out2:
            print("Failed to create self-signed certificate:", err2)
            return False
        thumb = out2.strip()
        print(f"Created self-signed certificate: {thumb}")

    sign_args = [signtool, "sign", "/sha1", thumb, "/s", "My", "/tr", ts_url, "/td", "sha256", "/fd", "sha256", os.fspath(path)]
    try:
        print(f"Signing {path.name} using certificate thumb {thumb}...")
        subprocess.run(sign_args, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"signtool signing failed: {exc}")
        return False

    try:
        secrets_dir.mkdir(parents=True, exist_ok=True)
        _ensure_gitignore_has_secrets()
    except Exception:
        pass
    pfx_path = secrets_dir / f"{app}_selfsign.pfx"
    env_pass = os.environ.get("SIGN_PFX_PASS")
    try:
        vfile2 = get_version_file()
        vmeta = json.loads(vfile2.read_text(encoding="utf-8")) if vfile2.exists() else {}
    except Exception:
        vmeta = {}
    cfg_pass = None
    if isinstance(vmeta.get("signing", {}).get("password"), str):
        cfg_pass = vmeta.get("signing", {}).get("password")
    final_pass = env_pass if env_pass is not None else (cfg_pass if cfg_pass is not None else "")

    try:
        if pfx_path.exists():
            pfx_path.unlink()
    except Exception:
        pass

    if final_pass:
        export_cmd = (
            "$ErrorActionPreference='Stop';"
            f"$pwd = ConvertTo-SecureString -String \"{final_pass}\" -Force -AsPlainText;"
            f"Export-PfxCertificate -Cert Cert:\\CurrentUser\\My\\{thumb} -FilePath \"{os.fspath(pfx_path)}\" -Password $pwd -Force;"
        )
        rc3, _, err3 = _ps(export_cmd)
        if rc3 != 0:
            print(f"Warning: could not export certificate to PFX with password: {err3}")
        else:
            print(f"Exported certificate to: {pfx_path} (password protected: yes)")
    else:
        try:
            certutil = shutil.which("certutil") or shutil.which(r"C:\\Windows\\System32\\certutil.exe")
            if certutil:
                cmd = [certutil, "-exportPFX", "-p", "", "My", thumb, os.fspath(pfx_path)]
                try:
                    print(f"Attempting certutil export to create unprotected PFX: {pfx_path}")
                    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    print(f"Exported certificate to: {pfx_path} (password protected: no)")
                    rc3 = 0
                except subprocess.CalledProcessError as ce:
                    rc3 = ce.returncode
                    err3 = ce.stderr
                    print(f"certutil export failed: {err3}")
            else:
                rc3 = 1
                err3 = "certutil not found"

            if rc3 != 0:
                print("Falling back to PowerShell Export-PfxCertificate with ProtectTo to avoid unprotected PFX error...")
                export_cmd = (
                    "$ErrorActionPreference='Stop';"
                    f"$p = Get-Item Cert:\\CurrentUser\\My\\{thumb};"
                    f"Export-PfxCertificate -Cert $p -FilePath \"{os.fspath(pfx_path)}\" -ProtectTo (Get-ChildItem Cert:\\CurrentUser\\My | Select-Object -First 1).Subject -Force;"
                )
                rc4, _, err4 = _ps(export_cmd)
                if rc4 != 0:
                    print(f"Warning: fallback PowerShell export failed: {err4}")
                else:
                    print(f"Exported certificate to: {pfx_path} (protected via ProtectTo)")
        except Exception as exc:
            print(f"Warning: could not export certificate to PFX (no password path): {exc}")

    print(f"Signed {path.name} successfully.")
    try:
        verify_args = [signtool, "verify", "/pa", "/v", os.fspath(path)]
        print(f"Verifying signature on {path.name}...")
        subprocess.run(verify_args, check=True)
        print(f"Signature verification passed for {path.name}.")
    except subprocess.CalledProcessError as exc:
        print(f"Warning: signature verification failed for {path.name}: {exc}")
        print("This likely means the certificate chain isn't trusted on this machine (self-signed certs are not trusted by default).")
        print("To publish publicly, obtain a Code Signing certificate from a trusted Certificate Authority (CA) and use it instead of a self-signed cert.")
        print("Recommended: use an EV Code Signing certificate (faster SmartScreen reputation), timestamp signatures with an RFC3161 server, and keep your PFX in secure storage (not in source control).")
        print(" - Use a CA-issued Code Signing certificate (not self-signed).")
        print(" - Consider EV Code Signing for immediate SmartScreen trust.")
        print(" - Always timestamp signatures using an RFC3161 timestamp server to keep signatures valid after cert expiry.")
        print(" - Keep your PFX/password in secure storage (Azure KeyVault, AWS Secrets Manager, Windows DPAPI, etc.). Do not commit it to Git.")
        print(" - Sign both the application exe and the installer exe/uninstaller.")
        print(" - After signing, test install on a clean Windows VM and check Windows Defender/SmartScreen behavior.")

    return True
