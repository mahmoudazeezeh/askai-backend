"""ASKAI real-world final check (run after restarting Windows).

  py scripts\\final_check.py            (opens a visible DOSBox window)
  py scripts\\final_check.py --hidden

It does NOT start the backend or the bridge itself - it checks that they came
up automatically at logon. Then, inside the user's real DOSBox + TASM:
  1. ASKAI GENERATE  -> complete program (code-only)
  2. TASM + TLINK the generated file, run it, compare its output
  3. English question, Arabizi question (DOS) and a real Arabic question (Manager channel)
  4. verify no original TASM file changed
A report is appended to docs\\FINAL_TEST_REPORT.md.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from windows_bridge.backend_client import BackendClient, BackendError  # noqa: E402
from windows_bridge.config import load_config  # noqa: E402
from windows_bridge.main import heartbeat_age  # noqa: E402

TASK = "print the numbers 1 to 9 on one line separated by single spaces"
EXPECTED = "1 2 3 4 5 6 7 8 9"
results: list[tuple[bool, str]] = []


def check(ok: bool, label: str) -> bool:
    results.append((bool(ok), label))
    print(f"[{'PASS' if ok else 'FAIL'}] {label}")
    return bool(ok)


def read(p: Path) -> str:
    try:
        return p.read_bytes().decode("cp437", "replace").replace("\r", "")
    except OSError:
        return ""


def tasm_snapshot(tasm: Path) -> dict:
    snap = {}
    for f in tasm.rglob("*"):
        rel = f.relative_to(tasm)
        if f.is_file() and rel.parts[0].upper() != "ASKAI" and f.name.upper() != "ASKAI.EXE":
            snap[str(rel)] = hashlib.sha1(f.read_bytes()).hexdigest()
    return snap


def dosbox(exe: str, tasm: Path, cmds: list[str], hidden: bool, timeout: int) -> None:
    args = [exe, "-noconsole", "-c", f'mount e "{tasm}"', "-c", "e:", "-c", "cd ASKAI\\FINALCHK"]
    for c in cmds:
        args += ["-c", c]
    args += ["-c", "exit"]
    env = dict(os.environ)
    if hidden:
        env["SDL_VIDEODRIVER"] = "dummy"
    subprocess.run(args, env=env, timeout=timeout, cwd=str(tasm / "ASKAI" / "FINALCHK"),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> int:
    hidden = "--hidden" in sys.argv
    cfg = load_config()
    tasm = Path(cfg.tasm_dir)
    up_min = ctypes.windll.kernel32.GetTickCount64() / 60000
    print(f"ASKAI final check - {time.strftime('%Y-%m-%d %H:%M')} - Windows up for {up_min:.0f} min")
    print(f"TASM folder: {tasm}   DOSBox: {cfg.dosbox_exe}\n")

    # 1. services started automatically
    try:
        with urllib.request.urlopen(cfg.backend_url + "/v1/health", timeout=10) as r:
            ok_backend = json.loads(r.read()).get("ok") is True
    except OSError:
        ok_backend = False
    check(ok_backend, f"backend running ({cfg.backend_url}) - started automatically")
    age = heartbeat_age()
    check(age is not None and age < 10, "bridge running (heartbeat) - started automatically")
    check((tasm / "ASKAI.EXE").is_file(), f"ASKAI.EXE present in {tasm}")
    if not (ok_backend and age is not None and age < 10):
        print("\nBackend or bridge is not running - stopping here.")
        return report(up_min)

    before = tasm_snapshot(tasm)
    work = tasm / "ASKAI" / "FINALCHK"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    # 2. generate + questions inside DOSBox
    t0 = time.time()
    dosbox(cfg.dosbox_exe, tasm, [
        f"e:\\askai GENERATE {TASK} > gen.txt",
        "e:\\askai What does the 8086 instruction XLAT do? Answer briefly. > en.txt",
        "e:\\askai shou el far2 bein JC w JB? > arz.txt",
    ], hidden, 900)
    gen = read(work / "GEN.TXT")
    m = re.search(r"Saved: \S*\\(FILE\d*)\.ASM", gen)
    code = gen.split("-" * 60)[0]
    check(bool(m), "ASKAI GENERATE produced and saved a program" + (f" ({m.group(1)}.ASM)" if m else ""))
    check(code.strip().upper().startswith("DOSSEG") and re.search(r"^END\s+MAIN\s*$", code, re.M | re.I),
          "code-only answer: complete program DOSSEG ... END MAIN")
    check(";" not in code and "```" not in code, "code-only answer: no comments, no Markdown fences")
    check("TASM/TLINK check: OK" in gen, "bridge verified the code with real TASM/TLINK")

    # 3. student's own build in DOSBox: TASM, TLINK, run
    if m:
        name = m.group(1)
        dosbox(cfg.dosbox_exe, tasm, [f"e:\\tasm {name}.asm > tasm.txt", f"e:\\tlink {name}.obj > tlink.txt",
                                      f"{name} > run.txt"], hidden, 120)
        tlog = read(work / "TASM.TXT")
        check("Error messages:    None" in tlog, f"TASM {name}.ASM: 0 errors")
        check((work / f"{name}.EXE").is_file(), f"TLINK {name}.OBJ: {name}.EXE created")
        out = " ".join(read(work / "RUN.TXT").split())
        check(out == EXPECTED, f"program output is '{out}' (expected '{EXPECTED}')")

    en, arz = read(work / "EN.TXT"), read(work / "ARZ.TXT")
    check("XLAT" in en.upper() and "ERROR" not in en[:40] and len(en) > 200, "English question answered in DOSBox")
    check(len(arz) > 200 and "ERROR" not in arz[:40] and all(ord(c) < 128 for c in arz),
          "Arabizi question answered in DOSBox (ASCII only)")

    # 4. real Arabic script (Manager / GUI channel, same backend + device token)
    try:
        r = BackendClient(cfg.backend_url, cfg.token).ask(
            {"mode": "ASK", "channel": "gui", "question": "ما الفرق بين التعليمتين MUL و IMUL؟ أجب باختصار."})
        ans = r.get("answer", "")
        arabic = sum(1 for c in ans if "\u0600" <= c <= "\u06FF")
        check(arabic > 30 and "IMUL" in ans.upper(), f"Arabic question answered in Arabic ({arabic} Arabic letters)")
        (work / "ARABIC_ANSWER.txt").write_text(ans, encoding="utf-8")
    except BackendError as e:
        check(False, f"Arabic question: {e}")

    check(tasm_snapshot(tasm) == before, "no original TASM file was modified")
    print(f"\nDuration: {time.time() - t0:.0f} s. Outputs kept in {work}")
    return report(up_min)


def report(up_min: float) -> int:
    passed = sum(ok for ok, _ in results)
    lines = [f"\n## Run {time.strftime('%Y-%m-%d %H:%M')} (Windows uptime {up_min:.0f} min)\n",
             f"Result: **{passed}/{len(results)} passed**\n"] + \
            [f"- {'PASS' if ok else 'FAIL'}: {label}" for ok, label in results]
    rep = ROOT / "docs" / "FINAL_TEST_REPORT.md"
    if not rep.exists():
        rep.write_text("# ASKAI final real-world test (after Windows restart)\n", encoding="utf-8")
    with open(rep, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"\nRESULT: {passed}/{len(results)} passed  -> report: {rep}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
