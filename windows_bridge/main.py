"""ASKAI Windows bridge: DOSBox shared folder  <->  ASKAI central backend.

  python -m windows_bridge.main            run the bridge (console)
  python -m windows_bridge.main --status   show configuration / connectivity
  python -m windows_bridge.main --enroll CODE [--backend URL] [--tasm DIR]
"""
from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path

from . import communication as comm
from .backend_client import BackendClient, BackendError
from .config import VERSION, ClientConfig, app_dir, detect_dosbox, load_config, save_config
from .tasm_check import check_code

log = logging.getLogger("askai.bridge")
HISTORY_FILE = "history.jsonl"
HEARTBEAT_FILE = "bridge.json"
KEEPALIVE_SECONDS = 600
MAX_TURNS = 6

DOS_HINTS = {
    "unauthorized": "This computer is not (or no longer) enrolled with the ASKAI server.\n"
                    "Open ASKAI Manager on Windows and run Setup > Enroll again.",
    "network": "Cannot reach the ASKAI server. Check the internet connection of\n"
               "this computer, then try again.",
    "timeout": "The ASKAI server did not answer in time. Try again, or ask a\nshorter question.",
    "tls": "Secure (HTTPS) connection to the ASKAI server failed. Check the\n"
           "computer's date/time and the backend URL in ASKAI Manager.",
    "config": "ASKAI is not configured correctly. Open ASKAI Manager > Setup.",
    "limit": "",
}


def setup_logging(console: bool = True) -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = logging.handlers.RotatingFileHandler(app_dir() / "bridge.log", maxBytes=512_000,
                                              backupCount=2, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    if console:
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        root.addHandler(sh)


class InstanceLock:
    """Only one bridge may serve a computer (lock file held open)."""

    def __init__(self, path: Path):
        self.path = path
        self.fh = None

    def acquire(self) -> bool:
        try:
            import msvcrt
            self.fh = open(self.path, "a+")
            msvcrt.locking(self.fh.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except (OSError, ImportError):
            if self.fh:
                self.fh.close()
                self.fh = None
            return False

    def release(self) -> None:
        if self.fh:
            try:
                import msvcrt
                self.fh.seek(0)
                msvcrt.locking(self.fh.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            self.fh.close()
            self.fh = None


class Bridge:
    def __init__(self, cfg: ClientConfig | None = None, poll: float = 0.2):
        self.cfg = cfg or load_config()
        self.poll = poll
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.sessions: "OrderedDict[str, list[dict]]" = OrderedDict()
        self.status = "stopped"
        self.last_error = ""
        self.requests_served = 0
        self.lock = InstanceLock(app_dir() / "bridge.lock")
        self.on_event = None   # callback(dict) for the GUI

    # ------------------------------------------------------------ control
    def start(self) -> bool:
        if self.thread and self.thread.is_alive():
            return True
        if not self.lock.acquire():
            self.status = "already running in another ASKAI process"
            return False
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run, name="askai-bridge", daemon=True)
        self.thread.start()
        return True

    def stop(self) -> None:
        owned = self.lock.fh is not None      # only the lock owner touches the heartbeat
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5)
        self.lock.release()
        self.status = "stopped"
        if owned:
            try:
                (app_dir() / HEARTBEAT_FILE).unlink()
            except OSError:
                pass

    def reload_config(self, cfg: ClientConfig) -> None:
        self.cfg = cfg

    # --------------------------------------------------------------- loop
    def _run(self) -> None:
        self.status = "running"
        log.info("bridge %s started, folder %s, backend %s", VERSION, self.cfg.comm_dir, self.cfg.backend_url)
        last_hb = 0.0
        last_ping = 0.0
        while not self.stop_event.is_set():
            try:
                if (self.cfg.extra.get("keep_server_awake", True)
                        and time.time() - last_ping > KEEPALIVE_SECONDS):
                    last_ping = time.time()
                    threading.Thread(target=self._keepalive, daemon=True).start()
                comm_dir = self.cfg.comm_dir
                if not self.cfg.tasm_dir or not Path(self.cfg.tasm_dir).is_dir():
                    self.status = "TASM folder not configured or missing"
                    self.stop_event.wait(2)
                    continue
                comm_dir.mkdir(exist_ok=True)
                if time.time() - last_hb > 2:
                    self._heartbeat()
                    last_hb = time.time()
                raw = comm.take_request(comm_dir)
                if raw is not None:
                    self.handle(raw)
                    continue
            except Exception as e:  # keep the bridge alive whatever happens
                self.last_error = str(e)
                log.exception("bridge loop error")
                self.stop_event.wait(1)
            self.stop_event.wait(self.poll)
        self.status = "stopped"

    def _heartbeat(self) -> None:
        self.status = "running"
        hb = {"pid": os.getpid(), "ts": time.time(), "comm_dir": str(self.cfg.comm_dir),
              "served": self.requests_served, "version": VERSION}
        tmp = app_dir() / f"{HEARTBEAT_FILE}.{os.getpid()}.tmp"   # own temp file per process
        try:
            tmp.write_text(json.dumps(hb), encoding="utf-8")
            os.replace(tmp, app_dir() / HEARTBEAT_FILE)
        except OSError:
            pass   # heartbeat is informational only

    def _keepalive(self) -> None:
        """Free cloud hosts (Render) sleep after ~15 min idle and do not always
        wake reliably; a tiny /v1/health call every 10 min keeps the server
        awake while any ASKAI computer is on."""
        try:
            BackendClient(self.cfg.backend_url).health()
            self.server_ok = True
        except BackendError as e:
            self.server_ok = False
            log.warning("server keep-alive failed: %s", e)

    # ----------------------------------------------------------- handling
    def handle(self, raw: bytes) -> None:
        t0 = time.time()
        comm_dir = self.cfg.comm_dir
        try:
            req = comm.parse_request(raw)
        except comm.ProtocolError as e:
            log.warning("invalid request ignored: %s", e)
            return
        log.info("request %s mode=%s file=%s", req.id, req.mode, req.file or "-")
        ok, dos_text, record = self.process(req)
        try:
            comm.write_response(comm_dir, req.id, ok, dos_text)
        except OSError as e:
            log.error("cannot write response: %s", e)
        record.update({"ts": time.time(), "id": req.id, "mode": req.mode, "file": req.file,
                       "ok": ok, "ms": int((time.time() - t0) * 1000), "channel": "dos"})
        self._append_history(record)
        self.requests_served += 1
        if self.on_event:
            try:
                self.on_event(record)
            except Exception:
                pass

    def process(self, req: comm.Request) -> tuple[bool, str, dict]:
        record = {"question": req.text[:2000]}
        if req.mode == "HISTORY":
            return True, self._history_text(req.session), record
        mapper = comm.PathMapper(self.cfg.tasm_dir, req.exedir)
        files, src_path = [], None
        try:
            if req.file:
                src_path = mapper.dos_to_host(req.cwd, req.file)
                files.append({"role": "source", "name": src_path.name.upper(),
                              "content": comm.read_text_file(src_path)})
            if req.log:
                lp = mapper.dos_to_host(req.cwd, req.log)
                files.append({"role": "log", "name": lp.name.upper(),
                              "content": comm.read_text_file(lp, 12_000)})
        except comm.ProtocolError as e:
            return False, f"ERROR: {e}\r\n", {**record, "error": str(e)}

        payload = {"mode": req.mode, "channel": "dos", "question": req.text, "files": files,
                   "history": self._context(req.session)}
        if self.cfg.prefer_provider and self.cfg.prefer_model:
            payload["prefer"] = {"provider": self.cfg.prefer_provider, "model": self.cfg.prefer_model}
        try:
            try:
                res = BackendClient(self.cfg.backend_url, self.cfg.token).ask(payload)
            except BackendError as e:
                if not (e.kind == "unauthorized" and e.status == 401 and self._auto_enroll()):
                    raise
                res = BackendClient(self.cfg.backend_url, self.cfg.token).ask(payload)
        except BackendError as e:
            self.last_error = str(e)
            hint = DOS_HINTS.get(e.kind, "")
            msg = f"ERROR: {e}\r\n" + (f"\r\n{hint}\r\n" if hint else "")
            log.warning("request %s failed: [%s] %s", req.id, e.kind, e)
            return False, msg, {**record, "error": f"[{e.kind}] {e}"}

        answer = res.get("answer", "")
        kind = res.get("kind", "text")
        if kind == "clarify":
            self._remember(req, "CLARIFY: " + answer)
            text = comm.format_for_dos(
                "ASKAI needs one detail before writing the code:\n\n  " + answer +
                "\n\nAnswer it with the same command (asksolve / askdraw) - your reply continues "
                "this conversation.")
            record.update({"answer": "CLARIFY: " + answer, "provider": res.get("provider"),
                           "model": res.get("model"), "kind": kind})
            return True, text, record
        if kind == "code":
            return self._code_answer(req, answer, res, mapper, record)
        footer = self._save_code(req, answer, src_path, mapper)
        self._remember(req, answer)
        text = comm.format_for_dos(answer)
        if res.get("truncated") or res.get("complete") is False:
            text += "\r\n[WARNING: the answer is incomplete - the AI stopped early. Ask again.]\r\n"
        if footer:
            text += "\r\n" + "\r\n".join(footer) + "\r\n"
        lim = res.get("limits") or {}
        text += (f"\r\n[{res.get('provider')}/{res.get('model')}"
                 f"{' +checked' if res.get('self_checked') else ''} | "
                 f"left today: {lim.get('left_today', '?')}]\r\n")
        record.update({"answer": answer, "provider": res.get("provider"), "model": res.get("model"),
                       "saved": footer})
        return True, text, record

    def _auto_enroll(self) -> bool:
        """Token unknown to the server (e.g. server database reset): register
        this computer again without a code (works when the server allows it)."""
        try:
            r = BackendClient(self.cfg.backend_url).enroll("", self.cfg.device_name or
                                                           os.environ.get("COMPUTERNAME", "PC"))
        except BackendError as e:
            log.warning("automatic re-registration failed: %s", e)
            return False
        self.cfg.client_id = r["client_id"]
        self.cfg.set_token(r["token"])
        save_config(self.cfg)
        log.info("re-registered automatically as %s", self.cfg.client_id)
        return True

    def _check(self, code: str):
        if not self.cfg.extra.get("tasm_check", True):
            return None
        try:
            return check_code(self.cfg.dosbox_exe, self.cfg.tasm_dir, code)
        except Exception as e:  # the check is a bonus, never fatal
            log.warning("tasm check failed: %s", e)
            return None

    def _code_answer(self, req, code: str, res: dict, mapper, record: dict):
        """Strict code-only answer: show only the code, plus one compact status line."""
        incomplete = res.get("complete") is False
        chk = None if incomplete else self._check(code)
        repaired = False
        if chk is not None and not chk.assembled and "Relative jump out of range" in chk.tasm_log:
            # deterministic TASM fix, no AI needed: JUMPS lets TASM extend short jumps
            fixed = comm.add_jumps_directive(code)
            if fixed != code:
                chk2 = self._check(fixed)
                if chk2 is not None and chk2.assembled:
                    code, chk, repaired = fixed, chk2, True
                    log.info("request %s: added JUMPS directive (jump out of range)", req.id)
        if chk is not None and not chk.assembled and chk.tasm_log:
            errors = "\n".join(ln.strip() for ln in chk.tasm_log.splitlines() if "**Error**" in ln)[:1500]
            fix = {"mode": "GENERATE", "channel": "dos", "files": [], "history": [],
                   "question": (f"Original request:\n{req.text}\n\nYour previous program:\n{code}\n\n"
                                f"TASM 2.02 reported these errors (line numbers refer to the program):\n"
                                f"{errors}\n\nReturn the corrected complete program.")}
            try:
                r2 = BackendClient(self.cfg.backend_url, self.cfg.token).ask(fix)
                if r2.get("kind") == "code":
                    chk2 = self._check(r2["answer"])
                    if chk2 is None or chk2.assembled:
                        code, chk, repaired = r2["answer"], chk2, True
                        log.info("request %s: code repaired after TASM errors", req.id)
            except BackendError as e:
                log.warning("repair request failed: %s", e)
        verified = None   # None = not checked, True = output matches task, False = not confirmed
        if (chk is not None and chk.assembled and chk.linked and chk.ran
                and self.cfg.extra.get("run_check", True)):
            for rnd in range(3):
                verdict = self._judge_output(req.text, code, chk.output)
                if verdict is None:
                    break
                if verdict == "CORRECT":
                    verified = True
                    break
                verified = False
                if rnd == 2:            # never replace code that was not judged
                    break
                chk2 = self._check(verdict)
                if chk2 is None or not (chk2.assembled and chk2.linked):
                    break
                code, chk, repaired = verdict, chk2, True
                log.info("request %s: code corrected after run check (round %d)", req.id, rnd + 1)
                if not chk2.ran:
                    verified = None
                    break
        self._remember(req, code)
        saved = None
        try:
            folder = mapper.dos_to_host(req.cwd, ".") if req.cwd else Path(self.cfg.tasm_dir)
            saved = comm.save_generated(folder, code)
        except (OSError, comm.ProtocolError, ValueError) as e:
            log.warning("could not save code: %s", e)
        status = []
        if incomplete:
            status.append("WARNING: the AI stopped before the end of the program - ask again")
        if saved:
            status.append(f"Saved: {mapper.host_to_dos(saved)}")
        if chk is not None:
            status.append("TASM/TLINK check: OK" + (" (auto-fixed)" if repaired else "")
                          if chk.assembled and chk.linked else
                          "TASM check FAILED: " + (next((ln.strip() for ln in chk.tasm_log.splitlines()
                                                         if "**Error**" in ln), "link error"))[:60])
            if chk.assembled and chk.linked:
                if verified is True:
                    status.append("Run check: output OK")
                elif verified is False:
                    status.append("Run check: output NOT confirmed - test it")
                elif not chk.ran:
                    status.append("Run check: needs keyboard input - test it")
        text = comm.format_for_dos(code, code=True)
        if status:
            text += "\r\n" + "-" * 60 + "\r\n" + "\r\n".join(status) + "\r\n"
        record.update({"answer": code, "provider": res.get("provider"), "model": res.get("model"),
                       "kind": "code", "saved": status})
        return True, text, record

    def _judge_output(self, task: str, code: str, output: str):
        """Show the AI the REAL output of its program. Returns "CORRECT",
        a corrected program, or None (no usable verdict)."""
        out = output.replace("\r", "")[:1500]
        q = ("Check an 8086 program against its task using its REAL output.\n\n"
             f"TASK:\n{task}\n\nPROGRAM:\n{code}\n\n"
             "This exact program was assembled with TASM, linked with TLINK and run in DOS with no "
             "keyboard input (standard input is empty). It printed exactly the text between the "
             f"markers:\n<<<OUTPUT\n{out}\nOUTPUT>>>\n\n"
             "Compare that output character by character with what the task requires.\n"
             "If it is exactly right, reply with the single word CORRECT.\n"
             "If the task needs keyboard input, judge only what this output proves and reply CORRECT "
             "unless it shows a bug.\n"
             "Otherwise find the bug and reply with the corrected complete program, following the "
             "CODE-ONLY RULE.")
        try:
            r = BackendClient(self.cfg.backend_url, self.cfg.token).ask(
                {"mode": "ASK", "channel": "dos", "question": q, "files": [], "history": []})
        except BackendError as e:
            log.warning("run check request failed: %s", e)
            return None
        if r.get("kind") == "code":
            return r.get("answer")
        if re.match(r"^\W*CORRECT\b", r.get("answer", "").strip().upper()):   # not "INCORRECT"
            return "CORRECT"
        return None

    def _save_code(self, req, answer, src_path, mapper) -> list[str]:
        if req.mode not in ("DEBUG", "SOLVE", "GENERATE"):
            return []
        code = comm.extract_program(answer)
        if not code:
            return []
        check_lines: list[str] = []
        if self.cfg.extra.get("tasm_check", True):
            try:
                chk = check_code(self.cfg.dosbox_exe, self.cfg.tasm_dir, comm.to_ascii(code)[0])
                if chk:
                    check_lines = chk.summary_lines()
            except Exception as e:   # the check is a bonus, never fatal
                log.warning("tasm check failed: %s", e)
        return self._save_code_files(req, code, src_path, mapper) + check_lines

    def _save_code_files(self, req, code, src_path, mapper) -> list[str]:
        try:
            if req.mode == "DEBUG" and src_path is not None:
                p = comm.save_fixed_copy(src_path, code)
                if p:
                    dos = mapper.host_to_dos(p)
                    stem = p.stem
                    return [f"Corrected copy saved as {dos}",
                            f"(your {src_path.name.upper()} was NOT changed). Build it with:",
                            f"  TASM {p.name}   then   TLINK {stem}.OBJ   then   {stem}"]
            else:
                folder = mapper.dos_to_host(req.cwd, ".") if req.cwd else Path(self.cfg.tasm_dir)
                p = comm.save_generated(folder, code)
                if p:
                    return [f"Program saved as {mapper.host_to_dos(p)}. Build it with:",
                            f"  TASM {p.name}   then   TLINK {p.stem}.OBJ   then   {p.stem}"]
        except (OSError, comm.ProtocolError, ValueError) as e:
            log.warning("could not save code: %s", e)
        return []

    # ------------------------------------------------------------ sessions
    def _context(self, session: str) -> list[dict]:
        msgs = []
        for turn in self.sessions.get(session, [])[-MAX_TURNS:]:
            msgs.append({"role": "user", "content": turn["q"]})
            msgs.append({"role": "assistant", "content": turn["a"][:3000]})
        return msgs

    def _remember(self, req, answer: str) -> None:
        q = f"[{req.mode}{' ' + req.file if req.file else ''}] {req.text}".strip()
        turns = self.sessions.setdefault(req.session, [])
        turns.append({"q": q[:2000], "a": answer, "mode": req.mode, "file": req.file, "ts": time.time()})
        self.sessions.move_to_end(req.session)
        while len(self.sessions) > 50:
            self.sessions.popitem(last=False)

    def _history_text(self, session: str) -> str:
        turns = self.sessions.get(session, [])
        if not turns:
            return ("CONVERSATION HISTORY\r\n--------------------\r\n"
                    "No questions in this session yet.\r\n")
        lines = ["CONVERSATION HISTORY (this session)", "-" * 35, ""]
        for i, t in enumerate(turns, 1):
            stamp = time.strftime("%H:%M", time.localtime(t["ts"]))
            q = " ".join(t["q"].split())
            a = " ".join(comm.to_ascii(t["a"])[0].split())
            lines.append(f"{i}. [{stamp}] Q: {q[:150]}")
            lines.append(f"   A: {a[:220]}{'...' if len(a) > 220 else ''}")
            lines.append("")
        lines.append("Full answers: ASKAI Manager > Recent requests on Windows.")
        return comm.format_for_dos("\n".join(lines))

    def _append_history(self, record: dict) -> None:
        p = app_dir() / HISTORY_FILE
        try:
            with open(p, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            if p.stat().st_size > 3_000_000:   # keep the log small
                lines = p.read_text(encoding="utf-8").splitlines()[-300:]
                p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass


def read_history(limit: int = 200) -> list[dict]:
    p = app_dir() / HISTORY_FILE
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines()[-limit:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def heartbeat_age() -> float | None:
    p = app_dir() / HEARTBEAT_FILE
    try:
        return time.time() - json.loads(p.read_text(encoding="utf-8"))["ts"]
    except (OSError, ValueError, KeyError):
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="askai-bridge")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--enroll", metavar="CODE", nargs="?", const="")
    ap.add_argument("--backend")
    ap.add_argument("--tasm")
    ap.add_argument("--name", default=os.environ.get("COMPUTERNAME", "device"))
    args = ap.parse_args(argv)
    setup_logging()
    cfg = load_config()
    if args.backend:
        cfg.backend_url = args.backend
    if args.tasm:
        cfg.tasm_dir = os.path.abspath(args.tasm)
    if not cfg.dosbox_exe:
        found = detect_dosbox()
        if found:
            cfg.dosbox_exe = found[0]
            args.backend = args.backend or cfg.backend_url
    if args.backend or args.tasm:
        save_config(cfg)
    if args.enroll is not None:
        try:
            r = BackendClient(cfg.backend_url).enroll(args.enroll, args.name)
        except BackendError as e:
            print("Enrollment failed:", e)
            return 1
        cfg.client_id = r["client_id"]
        cfg.set_token(r["token"])
        cfg.device_name = args.name
        save_config(cfg)
        print("Enrolled as", cfg.client_id)
        return 0
    if args.status:
        print("backend :", cfg.backend_url)
        print("tasm dir:", cfg.tasm_dir or "(not set)")
        print("client  :", cfg.client_id or "(not enrolled)")
        try:
            print("health  :", BackendClient(cfg.backend_url).health())
            if cfg.token:
                print("me      :", BackendClient(cfg.backend_url, cfg.token).me())
        except BackendError as e:
            print("backend error:", e)
        return 0
    b = Bridge(cfg)
    if not b.start():
        print("Another ASKAI bridge is already running on this computer.")
        return 1
    print(f"ASKAI bridge running. Folder: {cfg.comm_dir}  (Ctrl+C to stop)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        b.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
