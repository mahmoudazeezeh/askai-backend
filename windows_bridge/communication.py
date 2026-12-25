"""DOSBox <-> Windows file protocol, path mapping and DOS text conversion.

Protocol (all files in <TASM dir>\\ASKAI\\, 8.3 names, CP437, CRLF):

  ASKAI.EXE writes REQ.TMP, closes it, renames it to REQ.TXT (atomic for us)
      ASKAI/1
      ID=<8 hex>          unique per request
      SESSION=<8 hex>     conversation id (new on N / program start)
      EXEDIR=E:\\ASKAI\\    where ASKAI.EXE lives, as DOS sees it
      MODE=ASK|SOLVE|EXPLAIN|DEBUG|TRACE|REGS|GENERATE|HISTORY
      CWD=E:\\            current DOS directory
      FILE=FUN.ASM        optional source file (read-only)
      LOG=ERR.TXT         optional TASM log / program output (read-only)
      ---
      <free text>

  Bridge reads REQ.TXT, deletes it (= "picked up"), processes it, writes
  RESP.TMP and renames it to RESP.TXT (os.replace, atomic):
      ID=<same id>
      STATUS=OK|ERROR
      ---
      <answer, ASCII, max 78 columns>

The client ignores any RESP.TXT whose ID differs (stale answers).
"""
from __future__ import annotations

import ntpath
import os
import re
import textwrap
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

REQ_NAME, REQ_TMP = "REQ.TXT", "REQ.TMP"
RESP_NAME, RESP_TMP = "RESP.TXT", "RESP.TMP"
LAST_NAME = "LAST.TXT"
WIDTH = 78
MAX_SOURCE_CHARS = 40_000
MODES = {"ASK", "SOLVE", "EXPLAIN", "DEBUG", "TRACE", "REGS", "GENERATE", "HISTORY"}


class ProtocolError(Exception):
    pass


@dataclass
class Request:
    id: str
    session: str
    exedir: str
    mode: str
    cwd: str
    file: str
    log: str
    text: str


def parse_request(raw: bytes) -> Request:
    text = raw.decode("cp437", errors="replace").replace("\x1a", "")
    head, sep, body = text.partition("\r\n---\r\n")
    if not sep:
        head, sep, body = text.partition("\n---\n")
    if not sep:
        raise ProtocolError("missing '---' separator")
    lines = head.replace("\r", "").split("\n")
    if not lines or lines[0].strip() != "ASKAI/1":
        raise ProtocolError("bad magic line")
    fields = {}
    for line in lines[1:]:
        k, _, v = line.partition("=")
        fields[k.strip().upper()] = v.strip()
    rid = fields.get("ID", "")
    if not re.fullmatch(r"[0-9A-F]{8}", rid):
        raise ProtocolError("bad request id")
    mode = fields.get("MODE", "ASK").upper()
    if mode not in MODES:
        raise ProtocolError(f"unknown mode {mode}")
    return Request(id=rid, session=fields.get("SESSION", "")[:8], exedir=fields.get("EXEDIR", ""),
                   mode=mode, cwd=fields.get("CWD", ""), file=fields.get("FILE", ""),
                   log=fields.get("LOG", ""), text=body.strip())


# ------------------------------------------------------------ path mapping
class PathMapper:
    """Maps DOS paths (as seen inside DOSBox) to host paths, confined to the
    TASM directory. The DOS root is derived from EXEDIR sent by the client,
    so no drive letter is hard-coded."""

    def __init__(self, tasm_dir: str | Path, exedir: str):
        self.host_root = Path(tasm_dir).resolve()
        ed = exedir.rstrip("\\").upper()
        if ed.endswith("\\ASKAI"):
            ed = ed[: -len("\\ASKAI")]
        elif ed == "ASKAI" or not ed:
            ed = ""
        self.dos_root = (ed + "\\") if ed else ""

    def dos_to_host(self, cwd: str, name: str) -> Path:
        name = name.strip().strip('"')
        if not name:
            raise ProtocolError("empty file name")
        cwd = (cwd or self.dos_root or "C:\\").upper()
        drive = cwd[:2] if len(cwd) >= 2 and cwd[1] == ":" else ""
        n = name.upper().replace("/", "\\")
        if len(n) >= 2 and n[1] == ":":
            if len(n) == 2 or n[2] != "\\":           # "E:FILE.ASM" -> relative to cwd
                full = ntpath.join(cwd, n[2:]) if n[:2] == drive else n[:2] + "\\" + n[2:]
            else:
                full = n
        elif n.startswith("\\"):
            full = drive + n
        else:
            full = ntpath.join(cwd, n)
        full = ntpath.normpath(full)
        if not self.dos_root:
            raise ProtocolError("unknown DOS root (EXEDIR missing)")
        root = self.dos_root.rstrip("\\")
        if not (full == root or full.startswith(root + "\\")):
            raise ProtocolError(f"{name} is outside the TASM drive ({self.dos_root})")
        rel = full[len(root):].lstrip("\\")
        host = (self.host_root / rel).resolve()
        try:
            host.relative_to(self.host_root)
        except ValueError:
            raise ProtocolError(f"{name} is outside the TASM folder") from None
        return host

    def host_to_dos(self, host: Path) -> str:
        rel = Path(host).resolve().relative_to(self.host_root)
        return (self.dos_root + str(rel)).upper()


def read_text_file(path: Path, limit: int = MAX_SOURCE_CHARS) -> str:
    """Read a user file READ-ONLY (never opened for writing)."""
    if not path.is_file():
        raise ProtocolError(f"file not found: {path.name}")
    with open(path, "rb") as fh:  # read-only
        data = fh.read(limit + 1)
    text = data.decode("cp437", errors="replace").replace("\x1a", "")
    if len(text) > limit:
        text = text[:limit] + "\n; ... (file truncated by ASKAI)"
    return text


# ------------------------------------------------------- DOS text output
_UNI = {
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201c": '"', "\u201d": '"', "\u201e": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u2026": "...", "\u2022": "*", "\u00b7": "*",
    "\u2192": "->", "\u2190": "<-", "\u2194": "<->", "\u21d2": "=>", "\u2264": "<=", "\u2265": ">=",
    "\u2260": "!=", "\u00d7": "x", "\u00f7": "/", "\u2713": "OK", "\u2714": "OK", "\u2717": "X",
    "\u2718": "X", "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200b": "", "\u200e": "",
    "\u200f": "", "\u00b2": "^2", "\u00b3": "^3", "\u2070": "^0", "\u00b9": "^1", "\u2248": "~",
    "\u2502": "|", "\u2500": "-", "\u250c": "+", "\u2510": "+", "\u2514": "+", "\u2518": "+",
    "\u251c": "+", "\u2524": "+", "\u252c": "+", "\u2534": "+", "\u253c": "+", "\u2550": "=",
    "\u2551": "|", "\u00ab": "<<", "\u00bb": ">>", "\u2191": "^", "\u2193": "v",
}
_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+"
                     r"(?:[\s\d.,:;!?()\-]*[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]+)*")
ARABIC_NOTE = "[Arabic text - read it in the ASKAI Manager window]"


def to_ascii(text: str) -> tuple[str, bool]:
    """Return (ascii_text, had_arabic)."""
    had_arabic = bool(_ARABIC.search(text))
    text = _ARABIC.sub(ARABIC_NOTE, text)
    text = "".join(_UNI.get(ch, ch) for ch in text)
    text = unicodedata.normalize("NFKD", text)
    out = []
    for ch in text:
        if ch in "\r\n\t" or 32 <= ord(ch) < 127:
            out.append(ch)
        elif unicodedata.combining(ch):
            continue
        else:
            out.append("?")
    return "".join(out), had_arabic


def format_for_dos(answer: str, width: int = WIDTH, code: bool = False) -> str:
    text, _ = to_ascii(answer.replace("\r\n", "\n").replace("\r", "\n"))
    if code:   # bare program: no Markdown processing, no separators
        out = []
        for line in text.split("\n"):
            line = line.expandtabs(8).rstrip()
            while len(line) > width:
                out.append(line[:width])
                line = "  " + line[width:]
            out.append(line)
        return "\r\n".join(out).strip("\r\n") + "\r\n"
    lines_out: list[str] = []
    in_code = False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            lines_out.append("-" * 20 + (" CODE " if in_code else "------") + "-" * 20)
            continue
        line = line.expandtabs(8).rstrip()
        if in_code:
            while len(line) > width:
                lines_out.append(line[:width])
                line = "  " + line[width:]
            lines_out.append(line)
            continue
        m = re.match(r"^\s{0,3}(#{1,6})\s+(.*)$", line)
        if m:
            title = re.sub(r"[*_`]", "", m.group(2)).strip().upper()
            lines_out += [title, "-" * min(len(title), width)]
            continue
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        line = re.sub(r"__(.+?)__", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        if re.fullmatch(r"\s*[-*_]{3,}\s*", line):
            lines_out.append("-" * 40)
            continue
        if len(line) <= width or line.lstrip().startswith("|"):
            lines_out.append(line[: width * 3])
            continue
        indent = len(line) - len(line.lstrip())
        bullet = re.match(r"^(\s*(?:[-*+]|\d+[.)])\s+)", line)
        sub = " " * (len(bullet.group(1)) if bullet else indent)
        lines_out += textwrap.wrap(line, width=width, subsequent_indent=sub,
                                   break_long_words=True, break_on_hyphens=False) or [""]
    # collapse 3+ blank lines
    result, blank = [], 0
    for ln in lines_out:
        blank = blank + 1 if not ln.strip() else 0
        if blank <= 1:
            result.append(ln)
    return "\r\n".join(result).strip("\r\n") + "\r\n"


# ------------------------------------------------------------ code saving
_CODE_RE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[ \t]*\n(.*?)```", re.S)


def extract_program(answer: str) -> str | None:
    """Return the most complete assembly program in the answer, if any."""
    best = None
    for lang, code in _CODE_RE.findall(answer):
        up = code.upper()
        if lang.lower() not in ("", "asm", "assembly", "nasm", "masm", "tasm", "x86asm", "x86"):
            continue
        if not re.search(r"^\s*END\b", up, re.M):
            continue
        if not any(k in up for k in (".CODE", "PROC", "SEGMENT", "INT ")):
            continue
        if best is None or len(code) > len(best):
            best = code
    return best


def add_jumps_directive(code: str) -> str:
    """Insert TASM's JUMPS directive after the .model line (same case style),
    so conditional jumps farther than 127 bytes assemble. No-op if present."""
    lines = code.replace("\r\n", "\n").split("\n")
    if any(ln.strip().upper() == "JUMPS" for ln in lines):
        return code
    for i, ln in enumerate(lines):
        if ln.strip().upper().startswith(".MODEL"):
            word = "jumps" if ln.strip()[:6].islower() else "JUMPS"
            indent = ln[: len(ln) - len(ln.lstrip())]
            lines.insert(i + 1, indent + word)
            return "\n".join(lines)
    return code


def _write_exclusive(path: Path, code: str) -> bool:
    data, _ = to_ascii(code)
    data = data.replace("\r\n", "\n").replace("\n", "\r\n")
    try:
        with open(path, "x", encoding="cp437", newline="") as fh:   # 'x' = never overwrite
            fh.write(data.rstrip() + "\r\n")
        return True
    except FileExistsError:
        return False


def save_fixed_copy(source: Path, code: str) -> Path | None:
    """Save corrected code NEXT TO the source as NAME_F.ASM (8.3 safe).
    Never overwrites anything, never equals the original file name."""
    base = re.sub(r"[^A-Z0-9_]", "", source.stem.upper()) or "FILE"
    names = [f"{base[:6]}_F"] + [f"{base[:5]}_F{n}" for n in range(2, 10)] + \
            [f"{base[:4]}_F{n:02d}" for n in range(10, 100)]
    for n in names:
        if n == source.stem.upper():
            continue
        p = source.with_name(n + ".ASM")
        if _write_exclusive(p, code):
            return p
    return None


def save_generated(folder: Path, code: str) -> Path | None:
    """FILE.ASM, then FILE1.ASM, FILE2.ASM ... (8.3 names). Never overwrites:
    an existing name - the student's own FILE.ASM too - is simply skipped."""
    for n in range(0, 10000):
        p = folder / ("FILE.ASM" if n == 0 else f"FILE{n}.ASM")
        if not p.exists() and _write_exclusive(p, code):
            return p
    return None


# --------------------------------------------------------- response files
def write_response(comm_dir: Path, req_id: str, ok: bool, body: str) -> None:
    head = f"ID={req_id}\r\nSTATUS={'OK' if ok else 'ERROR'}\r\n---\r\n"
    data, _ = to_ascii(body)
    data = data.replace("\r\n", "\n").replace("\n", "\r\n")
    payload = (head + data).encode("cp437", errors="replace")
    tmp, final = comm_dir / RESP_TMP, comm_dir / RESP_NAME
    with open(tmp, "wb") as fh:
        fh.write(payload)
        fh.flush()
        os.fsync(fh.fileno())
    for attempt in range(25):            # DOSBox may hold an old RESP.TXT open
        try:
            os.replace(tmp, final)
            break
        except PermissionError:
            time.sleep(0.2)
    else:
        raise OSError("cannot publish RESP.TXT (file locked)")
    try:
        (comm_dir / LAST_NAME).write_bytes(data.encode("cp437", errors="replace"))
    except OSError:
        pass


def take_request(comm_dir: Path) -> bytes | None:
    """Return the bytes of REQ.TXT and delete it, or None if there is none."""
    p = comm_dir / REQ_NAME
    if not p.is_file():
        return None
    for attempt in range(10):
        try:
            raw = p.read_bytes()
            p.unlink()
            return raw
        except PermissionError:
            time.sleep(0.1)
        except FileNotFoundError:
            return None
    return None
