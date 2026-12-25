"""Verify AI-generated code with the student's REAL TASM + TLINK.

The code is copied to a private temporary folder, then a hidden DOSBox
(SDL dummy video driver) assembles, links and test-runs it (stdin = NUL,
hard time limit). Nothing is written into the TASM folder.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

CONF = """[sdl]
output=surface
[dosbox]
memsize=16
[cpu]
core=auto
cycles=max
[mixer]
nosound=true
[speaker]
pcspeaker=false
[autoexec]
"""


@dataclass
class CheckResult:
    assembled: bool
    linked: bool
    ran: bool
    tasm_log: str
    output: str
    note: str = ""

    def summary_lines(self) -> list[str]:
        if not self.assembled:
            errs = [ln.strip() for ln in self.tasm_log.splitlines()
                    if "**Error**" in ln or "*Warning*" in ln][:6]
            return ["TASM CHECK: your TASM reported problems in this code:"] + \
                   [f"  {e}" for e in errs] + ["Ask ASKAI to fix these errors."]
        lines = ["TASM CHECK: assembled and linked OK with your TASM/TLINK."]
        warns = [ln.strip() for ln in self.tasm_log.splitlines() if "*Warning*" in ln][:3]
        lines += [f"  {w}" for w in warns]
        if not self.linked:
            lines = ["TASM CHECK: assembled OK, but TLINK failed."]
        elif self.ran and self.output.strip():
            out = self.output.replace("\r", "").strip("\n")
            shown = out.splitlines()[:6]
            lines.append("Test run output (no keyboard input given):")
            lines += [f"  | {s[:70]}" for s in shown]
        elif self.note:
            lines.append(self.note)
        return lines


def check_code(dosbox_exe: str, tasm_dir: str, code: str, timeout: float = 25) -> CheckResult | None:
    if not dosbox_exe or not Path(dosbox_exe).is_file():
        return None
    tasm = Path(tasm_dir)
    if not (tasm / "TASM.EXE").exists() and not any(p.name.upper() == "TASM.EXE" for p in tasm.iterdir()):
        return None
    work = Path(tempfile.mkdtemp(prefix="askai_chk_"))
    try:
        (work / "CHK.ASM").write_bytes(code.replace("\r\n", "\n").replace("\n", "\r\n")
                                       .encode("cp437", errors="replace"))
        (work / "CHK.CNF").write_text(CONF)
        # the program run gets its own time limit inside DOS? DOSBox has none,
        # so we run assemble+link first, then a separate DOSBox for the run.
        build = [dosbox_exe, "-noconsole", "-conf", str(work / "CHK.CNF"),
                 "-c", f'mount t "{tasm}"', "-c", f'mount w "{work}"', "-c", "w:",
                 "-c", "t:\\tasm /z chk.asm > tasm.log", "-c", "t:\\tlink chk.obj > tlink.log",
                 "-c", "exit"]
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(build, env=env, timeout=timeout, creationflags=flags, cwd=str(work),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tlog = _read(work / "TASM.LOG")
        assembled = (work / "CHK.OBJ").exists() and "Error messages:    None" in tlog
        linked = (work / "CHK.EXE").exists()
        res = CheckResult(assembled, linked, False, tlog, "")
        if linked:
            run = [dosbox_exe, "-noconsole", "-conf", str(work / "CHK.CNF"),
                   "-c", f'mount w "{work}"', "-c", "w:", "-c", "chk < nul > out.txt", "-c", "exit"]
            try:
                subprocess.run(run, env=env, timeout=8, creationflags=flags, cwd=str(work),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                res.ran = True
                res.output = _read(work / "OUT.TXT")[:2000]
            except subprocess.TimeoutExpired:
                res.note = ("Test run: the program waits for keyboard input or loops; "
                            "run it yourself in DOSBox.")
        return res
    except (subprocess.TimeoutExpired, OSError) as e:
        return CheckResult(False, False, False, "", "", note=f"TASM check not possible: {e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _read(p: Path) -> str:
    try:
        return p.read_bytes().decode("cp437", errors="replace")
    except OSError:
        return ""
