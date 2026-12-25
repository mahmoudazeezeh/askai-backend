"""Build the deployable ASKAI package (run on the developer machine).

  py scripts\\build_package.py [--backend-url https://askai.example.com] [--enroll-code ENR-...]

Produces dist\\ASKAI-Package\\ and dist\\ASKAI-Package.zip containing:
  ASKAI-Setup.exe        one-file Windows app (setup wizard + manager + bridge,
                         Python runtime and ASKAI.EXE embedded)
  client_defaults.json   backend URL + enrollment code (NO provider API key)
  README-INSTALL.txt
Target computers need nothing else: no Python, no API key, no build.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend-url")
    ap.add_argument("--enroll-code")
    args = ap.parse_args()

    dos_exe = ROOT / "dos_client" / "ASKAI.EXE"
    if not dos_exe.is_file():
        print("dos_client\\ASKAI.EXE missing - run dos_client\\build_scripts\\build_dos_client.bat first")
        return 1

    defaults_src = ROOT / "installer" / "client_defaults.json"
    defaults = json.loads(defaults_src.read_text(encoding="utf-8")) if defaults_src.is_file() else {}
    if args.backend_url:
        defaults["backend_url"] = args.backend_url
    if args.enroll_code:
        defaults["enroll_code"] = args.enroll_code
    for k in list(defaults):
        if "api_key" in k.lower():
            print("refusing to package a provider API key")
            return 1

    work = ROOT / "build" / "pyinstaller"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
           "--name", "ASKAI-Setup", "--paths", str(ROOT),
           "--add-data", f"{dos_exe};.",
           "--hidden-import", "windows_bridge.main", "--hidden-import", "windows_gui.installer_ops",
           "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work),
           str(ROOT / "windows_gui" / "manager.py")]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)

    pkg = DIST / "ASKAI-Package"
    if pkg.exists():
        shutil.rmtree(pkg)
    pkg.mkdir(parents=True)
    shutil.copy2(work / "dist" / "ASKAI-Setup.exe", pkg / "ASKAI-Setup.exe")
    (pkg / "client_defaults.json").write_text(json.dumps(defaults, indent=2), encoding="utf-8")
    shutil.copy2(ROOT / "installer" / "README-INSTALL.txt", pkg / "README-INSTALL.txt")
    zpath = DIST / "ASKAI-Package.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in pkg.iterdir():
            z.write(f, f"ASKAI-Package/{f.name}")
    print(f"\nPackage ready: {pkg}\nZip: {zpath} ({zpath.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
