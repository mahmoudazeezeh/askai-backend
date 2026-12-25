"""Client-side configuration for the ASKAI Windows bridge.

Stored per Windows user in %APPDATA%\\ASKAI\\client.json. The device token
issued by the backend is encrypted with Windows DPAPI (only this Windows
user on this computer can decrypt it). No AI-provider key ever exists on
the client.
"""
from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import string
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NAME = "ASKAI"
VERSION = "1.0.0"
DEFAULT_BACKEND = "http://127.0.0.1:8787"


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    p = Path(base) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource_dir() -> Path:
    """Folder with bundled files (PyInstaller) or the project root."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- DPAPI
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> _Blob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def dpapi_protect(text: str) -> str:
    if os.name != "nt":
        return "plain:" + base64.b64encode(text.encode()).decode()
    out = _Blob()
    inp = _blob(text.encode("utf-8"))
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(inp), "ASKAI", None, None, None, 0x1,
                                                  ctypes.byref(out)):
        raise OSError("CryptProtectData failed")
    try:
        return base64.b64encode(ctypes.string_at(out.pbData, out.cbData)).decode()
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def dpapi_unprotect(b64: str) -> str:
    if not b64:
        return ""
    if b64.startswith("plain:"):
        return base64.b64decode(b64[6:]).decode()
    out = _Blob()
    inp = _blob(base64.b64decode(b64))
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(inp), None, None, None, None, 0x1,
                                                    ctypes.byref(out)):
        return ""
    try:
        return ctypes.string_at(out.pbData, out.cbData).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


# --------------------------------------------------------------- config
@dataclass
class ClientConfig:
    backend_url: str = DEFAULT_BACKEND
    tasm_dir: str = ""
    dosbox_exe: str = ""
    client_id: str = ""
    token_protected: str = ""
    device_name: str = ""
    prefer_provider: str = ""
    prefer_model: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def token(self) -> str:
        return dpapi_unprotect(self.token_protected)

    def set_token(self, token: str) -> None:
        self.token_protected = dpapi_protect(token) if token else ""

    @property
    def comm_dir(self) -> Path:
        return Path(self.tasm_dir) / "ASKAI"

    def is_ready(self) -> bool:
        return bool(self.tasm_dir and self.token_protected and self.backend_url)


def config_path() -> Path:
    return app_dir() / "client.json"


def load_config() -> ClientConfig:
    cfg = ClientConfig()
    p = config_path()
    if p.is_file():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            for k, v in data.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
        except (ValueError, OSError):
            pass
    else:
        d = load_defaults()
        cfg.backend_url = d.get("backend_url") or cfg.backend_url
    return cfg


def save_config(cfg: ClientConfig) -> None:
    p = config_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
    os.replace(tmp, p)


def load_defaults() -> dict:
    """client_defaults.json shipped in the installer package: backend URL and
    an (optional, revocable, limited-use) enrollment code. Never a provider key."""
    for p in (Path(sys.executable).parent / "client_defaults.json",
              resource_dir() / "client_defaults.json",
              resource_dir() / "installer" / "client_defaults.json"):
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                pass
    return {}


# ------------------------------------------------------------ detection
def is_tasm_dir(path: str | Path) -> bool:
    p = Path(path)
    return (p / "TASM.EXE").is_file() or any(f.name.upper() == "TASM.EXE" for f in _safe_iter(p))


def has_tlink(path: str | Path) -> bool:
    return any(f.name.upper() == "TLINK.EXE" for f in _safe_iter(Path(path)))


def _safe_iter(p: Path):
    try:
        return list(p.iterdir()) if p.is_dir() else []
    except OSError:
        return []


def fixed_drives() -> list[str]:
    drives = []
    if os.name == "nt":
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i, letter in enumerate(string.ascii_uppercase):
            if mask & (1 << i):
                root = f"{letter}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(root) == 3:  # DRIVE_FIXED
                    drives.append(root)
    return drives


def dosbox_conf_mounts() -> list[str]:
    """Host folders mounted in the user's DOSBox configuration files."""
    out = []
    local = os.environ.get("LOCALAPPDATA", "")
    for conf in Path(local, "DOSBox").glob("*.conf") if local else []:
        try:
            for line in conf.read_text(errors="ignore").splitlines():
                m = re.match(r'\s*mount\s+[a-z]\s+"?([^"\r\n]+?)"?\s*(-.*)?$', line, re.I)
                if m:
                    out.append(m.group(1).strip())
        except OSError:
            pass
    return out


def detect_tasm_dirs() -> list[str]:
    cands: list[str] = []
    for d in fixed_drives() or ["C:\\"]:
        for sub in ("TASM", "DOS\\TASM", "TASM\\BIN", "BORLAND\\TASM", "TC\\BIN", "8086", "DOSBOX\\TASM"):
            cands.append(os.path.join(d, sub))
        # one level scan of each drive root for a folder containing TASM.EXE
        for child in _safe_iter(Path(d)):
            if child.is_dir() and child.name.lower() not in ("windows", "program files",
                                                              "program files (x86)", "programdata",
                                                              "$recycle.bin", "users"):
                cands.append(str(child))
    cands = dosbox_conf_mounts() + cands
    seen, found = set(), []
    for c in cands:
        key = os.path.normcase(os.path.abspath(c))
        if key in seen:
            continue
        seen.add(key)
        if is_tasm_dir(c):
            found.append(os.path.abspath(c))
    return found


def detect_dosbox() -> list[str]:
    found = []
    pf = [os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for base in filter(None, pf):
        for d in Path(base).glob("DOSBox*"):
            for exe in ("DOSBox.exe", "dosbox.exe", "dosbox-x.exe"):
                if (d / exe).is_file():
                    found.append(str(d / exe))
        for d in Path(base).glob("Programs/DOSBox*"):
            if (d / "DOSBox.exe").is_file():
                found.append(str(d / "DOSBox.exe"))
    if os.name == "nt":
        try:
            import winreg
            for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                              (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                              (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        for i in range(winreg.QueryInfoKey(k)[0]):
                            try:
                                with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sk:
                                    name = winreg.QueryValueEx(sk, "DisplayName")[0]
                                    if "dosbox" in name.lower():
                                        loc = winreg.QueryValueEx(sk, "InstallLocation")[0]
                                        for exe in ("DOSBox.exe", "dosbox-x.exe"):
                                            if loc and Path(loc, exe).is_file():
                                                found.append(str(Path(loc, exe)))
                            except OSError:
                                continue
                except OSError:
                    continue
        except ImportError:
            pass
    uniq = []
    for f in found:
        if os.path.normcase(f) not in map(os.path.normcase, uniq):
            uniq.append(f)
    return uniq


def windows_version() -> str:
    if os.name != "nt":
        return "not Windows"
    v = sys.getwindowsversion()
    if v.major == 10 and v.build >= 22000:
        return f"Windows 11 (build {v.build})"
    if v.major == 10:
        return f"Windows 10 (build {v.build})"
    return f"Windows {v.major}.{v.minor} (build {v.build}) - not officially supported"
