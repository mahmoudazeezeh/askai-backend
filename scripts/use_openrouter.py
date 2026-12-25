"""Switch ASKAI to OpenRouter (model openrouter/free) on this computer.

Run it in a terminal:   py scripts\\use_openrouter.py

1. asks for your OpenRouter key (hidden while you type) and checks it with OpenRouter
2. stores it only in %LOCALAPPDATA%\\ASKAI-Backend\\backend.env (outside the project)
3. points the ASKAI bridge at the backend on this computer (http://127.0.0.1:8787)
4. starts that backend now and, if you agree, at every Windows logon
5. restarts the ASKAI bridge so it uses the new settings
"""
from __future__ import annotations

import getpass
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend.settings import DEFAULT_CHAIN  # noqa: E402

LOCAL = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ASKAI-Backend"
ENV_FILE = LOCAL / "backend.env"
CLIENT_JSON = Path(os.environ.get("APPDATA", str(Path.home()))) / "ASKAI" / "client.json"
STARTUP = (Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu"
           / "Programs" / "Startup")
LOCAL_URL = "http://127.0.0.1:8787"
OPENROUTER = "https://openrouter.ai/api/v1"


def http(method: str, url: str, key: str = "", body: dict | None = None, timeout: int = 60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("X-Title", "ASKAI 8086 Assistant")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, {"error": str(e)}


def ask_yes(question: str) -> bool:
    return input(f"{question} [Y/n] ").strip().lower() in ("", "y", "yes")


def check_key(key: str) -> bool:
    status, data = http("GET", f"{OPENROUTER}/key", key, timeout=30)
    if status != 200:
        print(f"  OpenRouter rejected the key (HTTP {status}): {str(data)[:200]}")
        return False
    d = data.get("data", {})
    print(f"  key OK  (free tier: {d.get('is_free_tier')}, limit: {d.get('limit')}, "
          f"used: {d.get('usage')})")
    status, data = http("POST", f"{OPENROUTER}/chat/completions", key, {
        "model": "openrouter/free",
        "messages": [{"role": "user", "content": "Reply with the single word OK."}],
        "max_tokens": 200}, timeout=90)
    if status == 200:
        reply = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        print(f"  test answer from {data.get('model')}: {reply.strip()[:40]!r}")
    else:
        print(f"  warning: test request failed (HTTP {status}): {str(data)[:200]}")
        print("  the key is saved anyway; free models are sometimes busy for a minute.")
    return True


def save_env(key: str) -> None:
    LOCAL.mkdir(parents=True, exist_ok=True)
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.is_file() else []
    want = {"ASKAI_OPENROUTER_API_KEY": key, "ASKAI_CHAIN": DEFAULT_CHAIN,
            "ASKAI_HOST": "127.0.0.1", "ASKAI_PORT": "8787", "ASKAI_OPEN_ENROLLMENT": "1"}
    keep_existing = {"ASKAI_HOST", "ASKAI_PORT", "ASKAI_OPEN_ENROLLMENT"}
    out, done = [], set()
    for line in lines:
        m = re.match(r"\s*([A-Z0-9_]+)\s*=", line)
        name = m.group(1) if m else None
        if name in want:
            if name in done:
                continue
            done.add(name)
            if name in keep_existing and line.split("=", 1)[1].strip():
                out.append(line)
            else:
                out.append(f"{name}={want[name]}")
        else:
            out.append(line)
    for name, value in want.items():
        if name not in done:
            out.append(f"{name}={value}")
    if not any(re.match(r"\s*ASKAI_DB\s*=", ln) for ln in out):
        out.append(f"ASKAI_DB={LOCAL / 'askai.sqlite3'}")
    tmp = ENV_FILE.with_suffix(".tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    os.replace(tmp, ENV_FILE)
    print(f"  saved in {ENV_FILE}")


def point_bridge_here() -> None:
    if not CLIENT_JSON.is_file():
        print(f"  {CLIENT_JSON} not found - run ASKAI-Setup first.")
        return
    cfg = json.loads(CLIENT_JSON.read_text(encoding="utf-8"))
    old = cfg.get("backend_url", "")
    if old.rstrip("/") == LOCAL_URL:
        print(f"  bridge already uses {LOCAL_URL}")
        return
    cfg.setdefault("extra", {})["previous_backend_url"] = old
    cfg["backend_url"] = LOCAL_URL      # the bridge registers again by itself (new token)
    tmp = CLIENT_JSON.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    os.replace(tmp, CLIENT_JSON)
    print(f"  bridge: {old} -> {LOCAL_URL}  (old address kept in client.json 'extra')")


def pythonw() -> str:
    w = Path(sys.executable).with_name("pythonw.exe")
    return str(w if w.is_file() else Path(sys.executable))


def backend_pids() -> list[str]:
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    return sorted({ln.split()[-1] for ln in out.splitlines()
                   if "127.0.0.1:8787" in ln and "LISTENING" in ln})


def restart_backend() -> bool:
    if http("GET", f"{LOCAL_URL}/v1/health", timeout=3)[0] == 200:
        for pid in backend_pids():
            subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
        time.sleep(1)
    service = ROOT / "scripts" / "backend_service.pyw"
    flags = 0x00000008 | 0x00000200           # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([pythonw(), str(service)], cwd=str(ROOT), creationflags=flags,
                     close_fds=True)
    for _ in range(30):
        time.sleep(0.5)
        status, data = http("GET", f"{LOCAL_URL}/v1/health", timeout=3)
        if status == 200:
            print(f"  backend running on {LOCAL_URL} (version {data.get('version', '?')})")
            return True
    print(f"  backend did not start - see {LOCAL / 'backend.log'}")
    return False


def make_backend_shortcut() -> None:
    lnk = STARTUP / "ASKAI Backend.lnk"
    service = ROOT / "scripts" / "backend_service.pyw"
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
          "$s.TargetPath=$env:TGT;$s.Arguments='\"'+$env:ARG+'\"';"
          "$s.WorkingDirectory=$env:WD;$s.WindowStyle=7;$s.Save()")
    env = dict(os.environ, LNK=str(lnk), TGT=pythonw(), ARG=str(service), WD=str(ROOT))
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env,
                       capture_output=True, text=True)
    print(f"  created {lnk}" if r.returncode == 0 else f"  shortcut failed: {r.stderr[:200]}")


def restart_bridge() -> None:
    subprocess.run(["taskkill", "/IM", "ASKAI-Manager.exe", "/F"], capture_output=True)
    time.sleep(1)
    lnk = STARTUP / "ASKAI Bridge.lnk"
    if lnk.is_file():
        os.startfile(str(lnk))
        print("  ASKAI bridge restarted")
    else:
        print("  start 'ASKAI Manager' yourself (no Startup shortcut found)")


def main() -> int:
    print("ASKAI -> OpenRouter (model openrouter/free)\n")
    key = getpass.getpass("Paste your OpenRouter API key (it stays hidden) and press Enter: ").strip()
    if not key:
        print("No key given - nothing changed.")
        return 1
    print("\n1) checking the key with OpenRouter")
    if not check_key(key):
        return 1
    print("\n2) saving the key on this computer")
    save_env(key)
    print("\n3) ASKAI bridge -> backend on this computer")
    point_bridge_here()
    print("\n4) starting the backend")
    restart_backend()
    if not (STARTUP / "ASKAI Backend.lnk").is_file() and ask_yes(
            "   Start the backend automatically at every Windows logon?"):
        make_backend_shortcut()
    print("\n5) restarting the ASKAI bridge (closes the ASKAI Manager window if it is open)")
    if ask_yes("   Restart it now?"):
        restart_bridge()
    print("\nDone. In DOSBox type:  tasm1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
