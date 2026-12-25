"""ASKAI security audit: search for provider API keys / admin token anywhere
they must NOT be. Secrets are read from the backend env file into memory and
are never printed (only file names and which secret matched).

  py scripts\\security_audit.py [--env PATH] [--tasm C:\\TASM]
Exit code 0 = clean, 1 = a secret was found somewhere it should not be.
"""
from __future__ import annotations

import argparse
import base64
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECRET_NAMES = ("ASKAI_GEMINI_API_KEY", "ASKAI_GROQ_API_KEY", "ASKAI_OPENROUTER_API_KEY",
                "ASKAI_OPENAI_API_KEY", "ASKAI_ADMIN_TOKEN")


def load_secrets(env: Path) -> dict[str, str]:
    out = {}
    for line in env.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() in SECRET_NAMES and v.strip():
            out[k.strip()] = v.strip()
    return out


def variants(value: str) -> list[bytes]:
    """The secret itself, UTF-16 (Windows exe strings), and base64."""
    v = value.encode()
    return [v, value.encode("utf-16-le"), base64.b64encode(v)[:24]]


def scan(paths: list[Path], secrets: dict[str, str], skip: set[Path]) -> list[str]:
    hits, files = [], 0
    pats = {name: variants(val) for name, val in secrets.items()}
    for base in paths:
        if not base.exists():
            continue
        items = [base] if base.is_file() else base.rglob("*")
        for f in items:
            try:
                if not f.is_file() or f.resolve() in skip or f.stat().st_size > 200_000_000:
                    continue
                data = f.read_bytes()
            except OSError:
                continue
            files += 1
            for name, pv in pats.items():
                if any(p in data for p in pv):
                    hits.append(f"{name} found in {f}")
    print(f"  scanned {files} files")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    appdata = Path(os.environ.get("APPDATA", ""))
    ap.add_argument("--env", default=str(local / "ASKAI-Backend" / "backend.env"))
    ap.add_argument("--tasm", default="C:\\TASM")
    a = ap.parse_args()
    env = Path(a.env)
    secrets = load_secrets(env)
    print(f"Secrets loaded from {env}: {', '.join(secrets) or 'none'} (values not shown)")
    groups = {
        "project source + docs + tests": [ROOT],
        "DOS client (TASM folder: ASKAI.EXE, exchange folder)": [Path(a.tasm) / "ASKAI.EXE", Path(a.tasm) / "ASKAI"],
        "installer package (dist)": [ROOT / "dist"],
        "installed manager": [local / "Programs" / "ASKAI"],
        "client config, bridge logs, history": [appdata / "ASKAI"],
        "backend logs (secrets file itself excluded)": [local / "ASKAI-Backend"],
        "DOSBox configuration": [local / "DOSBox"],
    }
    skip = {env.resolve()}
    for p in (local / "ASKAI-Backend").glob("*.sqlite3*"):
        pass  # the database is scanned too: it must contain no secrets
    bad = []
    for label, paths in groups.items():
        print(f"- {label}")
        h = scan(paths, secrets, skip)
        bad += h
        print("  " + ("CLEAN" if not h else "FOUND: " + "; ".join(h)))
    print("\nRESULT:", "CLEAN - no secret outside the backend env file" if not bad else "SECRETS EXPOSED")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
