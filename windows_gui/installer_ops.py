"""Installation operations used by the setup wizard (no GUI code here).

Rules: never modify or overwrite existing TASM files. The only things
created in the TASM folder are ASKAI.EXE and TASM1.EXE (only if absent,
identical, or an older ASKAI build) and the ASKAI\\ communication sub-folder.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from windows_bridge.config import app_dir, resource_dir

SIGNATURE = b"ASKAI - 8086 Assembly AI Assistant"
INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / "ASKAI"
EXE_NAME = "ASKAI-Manager.exe"


def bundled_dos_exe() -> Path:
    for p in (resource_dir() / "ASKAI.EXE", resource_dir() / "dos_client" / "ASKAI.EXE"):
        if p.is_file():
            return p
    raise FileNotFoundError("ASKAI.EXE is missing from the installation package")


# TASM1.EXE is the same program; run under that name it starts in command mode.
DOS_NAMES = ("ASKAI.EXE", "TASM1.EXE")
OLD_DOS_NAMES = ("ASKAI1.EXE",)   # earlier name of TASM1.EXE, removed on uninstall


def install_dos_client(tasm_dir: str) -> str:
    """Copy ASKAI.EXE (and TASM1.EXE) into the TASM folder. Returns a message."""
    tasm = Path(tasm_dir)
    comm = tasm / "ASKAI"
    if comm.exists() and not comm.is_dir():
        raise RuntimeError(f"{comm} exists and is not a folder - not touching it")
    comm.mkdir(exist_ok=True)
    return "; ".join(_install_one(tasm, name) for name in DOS_NAMES)


def _install_one(tasm: Path, name: str) -> str:
    src = bundled_dos_exe()
    dst = tasm / name
    new = src.read_bytes()
    if dst.exists():
        old = dst.read_bytes()
        if old == new:
            return f"{name} already up to date in {tasm}"
        if SIGNATURE not in old:
            raise RuntimeError(f"{dst} exists but is NOT an ASKAI program - it was left untouched. "
                               "Rename that file yourself, then run setup again.")
        tmp = dst.with_suffix(".NEW")
        tmp.write_bytes(new)
        os.replace(tmp, dst)
        return f"{name} updated in {tasm}"
    with open(dst, "xb") as fh:   # exclusive create - never overwrite
        fh.write(new)
    return f"{name} installed in {tasm}"


def uninstall_dos_client(tasm_dir: str) -> list[str]:
    msgs = []
    tasm = Path(tasm_dir)
    for name in DOS_NAMES + OLD_DOS_NAMES:
        dst = tasm / name
        if dst.is_file() and SIGNATURE in dst.read_bytes():
            dst.unlink()
            msgs.append(f"removed {dst}")
    comm = tasm / "ASKAI"
    for name in ("REQ.TXT", "REQ.TMP", "RESP.TXT", "RESP.TMP", "LAST.TXT", "BRIDGE.TXT"):
        try:
            (comm / name).unlink()
        except OSError:
            pass
    try:
        comm.rmdir()
        msgs.append(f"removed {comm}")
    except OSError:
        pass
    return msgs


def install_manager_copy() -> Path:
    """When running the frozen setup exe from a USB stick / download folder,
    copy it to %LOCALAPPDATA%\\Programs\\ASKAI so shortcuts keep working."""
    if not getattr(sys, "frozen", False):
        return Path(sys.executable)
    me = Path(sys.executable).resolve()
    target = INSTALL_DIR / EXE_NAME
    if me == target.resolve():
        return target
    INSTALL_DIR.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".new")
    shutil.copy2(me, tmp)
    for _ in range(20):
        try:
            os.replace(tmp, target)
            break
        except PermissionError:   # old manager still running
            time.sleep(0.25)
    defaults = me.parent / "client_defaults.json"
    if defaults.is_file():
        shutil.copy2(defaults, INSTALL_DIR / "client_defaults.json")
    return target


def launch_command(headless: bool) -> tuple[str, str, str]:
    """(target, arguments, working dir) to start the manager."""
    args = "--headless" if headless else ""
    if getattr(sys, "frozen", False):
        target = INSTALL_DIR / EXE_NAME
        if not target.exists():
            target = Path(sys.executable)
        return str(target), args, str(target.parent)
    pyw = Path(sys.executable).with_name("pythonw.exe")
    root = Path(__file__).resolve().parent.parent
    return str(pyw if pyw.exists() else sys.executable), f"-m windows_gui.manager {args}".strip(), str(root)


def _ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def create_shortcut(lnk: Path, target: str, args: str, workdir: str, desc: str) -> None:
    lnk.parent.mkdir(parents=True, exist_ok=True)
    script = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut(" + _ps_quote(str(lnk)) + ");"
              "$s.TargetPath=" + _ps_quote(target) + ";$s.Arguments=" + _ps_quote(args) + ";"
              "$s.WorkingDirectory=" + _ps_quote(workdir) + ";$s.Description=" + _ps_quote(desc) + ";"
              "$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)


def shortcut_paths() -> dict[str, Path]:
    appdata = Path(os.environ.get("APPDATA", ""))
    desktop = Path(os.environ.get("USERPROFILE", "")) / "Desktop"
    try:  # real Desktop location (may be redirected to OneDrive)
        import ctypes
        from ctypes import wintypes
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0:
            desktop = Path(buf.value)
    except Exception:
        pass
    return {
        "startup": appdata / r"Microsoft\Windows\Start Menu\Programs\Startup" / "ASKAI Bridge.lnk",
        "menu": appdata / r"Microsoft\Windows\Start Menu\Programs" / "ASKAI Manager.lnk",
        "desktop": desktop / "ASKAI Manager.lnk",
    }


def create_shortcuts(startup: bool, desktop: bool) -> list[str]:
    done = []
    paths = shortcut_paths()
    t, a, w = launch_command(headless=False)
    create_shortcut(paths["menu"], t, a, w, "ASKAI 8086 assistant manager")
    done.append("Start menu shortcut")
    if desktop:
        create_shortcut(paths["desktop"], t, a, w, "ASKAI 8086 assistant manager")
        done.append("desktop shortcut")
    if startup:
        t, a, w = launch_command(headless=True)
        create_shortcut(paths["startup"], t, a, w, "ASKAI bridge for DOSBox (background)")
        done.append("start bridge automatically at Windows logon")
    return done


def remove_shortcuts() -> None:
    for p in shortcut_paths().values():
        try:
            p.unlink()
        except OSError:
            pass


def dosbox_conf_for(dosbox_exe: str) -> Path | None:
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "DOSBox"
    confs = sorted(local.glob("dosbox-*.conf"), key=lambda p: p.stat().st_mtime, reverse=True)
    exe_dir = Path(dosbox_exe).parent.name.lower() if dosbox_exe else ""
    for c in confs:
        if c.stem.lower().replace("dosbox-", "") in exe_dir:
            return c
    return confs[0] if confs else None


def autoexec_lines(text: str, tasm_dir: str, drive: str = "E") -> list[str]:
    """Lines missing from a DOSBox configuration so that DOSBox starts in the
    TASM folder and TASM1 / TASM work from any sub-folder."""
    d = drive.lower()
    low = text.lower()
    lines = []
    if f"mount {d} " not in low:
        lines += [f'mount {d} "{tasm_dir}"', f"{d}:"]
    has_path = any(ln.strip().startswith(("set path", "path ", "path="))
                   and f"{d}:\\" in ln for ln in low.splitlines())
    if not has_path:
        lines.append(f"set path=z:\\;{d}:\\")
    return lines


def add_dosbox_autoexec(dosbox_exe: str, tasm_dir: str, drive: str = "E") -> str:
    """Append 'mount e <tasm>', 'e:' and 'set path=z:\\;e:\\' to the DOSBox
    [autoexec] (only the lines that are missing; a .bak backup is made)."""
    conf = dosbox_conf_for(dosbox_exe)
    if not conf:
        return "DOSBox configuration file not found - add the mount line yourself."
    text = conf.read_text(errors="ignore")
    if "[autoexec]" not in text.lower():
        return "No [autoexec] section in DOSBox configuration - left unchanged."
    lines = autoexec_lines(text, tasm_dir, drive)
    if not lines:
        return f"DOSBox already starts on drive {drive}: - configuration left unchanged."
    shutil.copy2(conf, conf.with_suffix(conf.suffix + ".askai.bak"))
    nl = "\r\n" if "\r\n" in text else "\n"
    conf.write_text(text.rstrip() + nl + nl.join(lines) + nl)
    return f"DOSBox autoexec ({conf.name}, backup kept): added " + " / ".join(lines)


def config_cleanup() -> None:
    for name in ("client.json", "bridge.json"):
        try:
            (app_dir() / name).unlink()
        except OSError:
            pass
