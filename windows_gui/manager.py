"""ASKAI Manager - setup wizard + management window + background bridge.

  ASKAI-Manager.exe              open the manager (runs setup on first start)
  ASKAI-Manager.exe --setup      run the setup wizard again
  ASKAI-Manager.exe --headless   run only the bridge, no window (Startup)
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from windows_bridge import communication as comm  # noqa: E402
from windows_bridge.backend_client import BackendClient, BackendError, check_url  # noqa: E402
from windows_bridge.config import (VERSION, app_dir, detect_dosbox, detect_tasm_dirs, has_tlink,  # noqa: E402
                                   is_tasm_dir, load_config, load_defaults, save_config,
                                   windows_version)
from windows_bridge.main import Bridge, heartbeat_age, read_history, setup_logging  # noqa: E402
from windows_gui import installer_ops as ops  # noqa: E402

MODES = [("ASK", "Ask a question"), ("SOLVE", "Solve an exercise"), ("TRACE", "Trace instructions"),
         ("REGS", "Registers and FLAGS"), ("GENERATE", "Generate code"), ("EXPLAIN", "Explain code"),
         ("DEBUG", "Debug code")]


def run_bg(fn, done):
    """Run fn() in a thread, deliver (result, error) to done() on the Tk thread."""
    root = tk._default_root

    def work():
        try:
            r, e = fn(), None
        except Exception as ex:  # noqa: BLE001
            r, e = None, ex
        root.after(0, lambda: done(r, e))
    threading.Thread(target=work, daemon=True).start()


# ======================================================================
#  Setup wizard
# ======================================================================
class SetupWizard(tk.Toplevel):
    def __init__(self, master, on_done):
        super().__init__(master)
        self.on_done = on_done
        self.title("ASKAI Setup")
        self.resizable(False, False)
        self.cfg = load_config()
        defaults = load_defaults()
        pad = {"padx": 10, "pady": 4}
        f = ttk.Frame(self, padding=12)
        f.grid(sticky="nsew")

        ttk.Label(f, text="ASKAI - 8086 Assembly AI Assistant", font=("Segoe UI", 13, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text=f"Setup {VERSION}   |   {windows_version()}").grid(row=1, column=0, columnspan=3, sticky="w")

        ttk.Label(f, text="TASM folder:").grid(row=2, column=0, sticky="w", **pad)
        self.tasm = ttk.Combobox(f, width=48)
        self.tasm.grid(row=2, column=1, **pad)
        ttk.Button(f, text="Browse...", command=self.browse_tasm).grid(row=2, column=2, **pad)
        self.tasm_status = ttk.Label(f, text="searching for TASM...")
        self.tasm_status.grid(row=3, column=1, sticky="w", padx=10)
        self.tasm.bind("<<ComboboxSelected>>", lambda e: self.validate_tasm())
        self.tasm.bind("<FocusOut>", lambda e: self.validate_tasm())

        ttk.Label(f, text="DOSBox:").grid(row=4, column=0, sticky="w", **pad)
        self.dosbox = ttk.Combobox(f, width=48)
        self.dosbox.grid(row=4, column=1, **pad)
        ttk.Button(f, text="Browse...", command=self.browse_dosbox).grid(row=4, column=2, **pad)

        ttk.Label(f, text="ASKAI server:").grid(row=5, column=0, sticky="w", **pad)
        self.url = ttk.Entry(f, width=50)
        self.url.insert(0, self.cfg.backend_url or defaults.get("backend_url", ""))
        self.url.grid(row=5, column=1, **pad)

        ttk.Label(f, text="Enrollment code:").grid(row=6, column=0, sticky="w", **pad)  # optional
        self.code = ttk.Entry(f, width=50, show="*")
        self.code.insert(0, defaults.get("enroll_code", ""))
        self.code.grid(row=6, column=1, **pad)
        hint = "(optional - leave empty, this server registers computers automatically)"
        if defaults.get("enroll_code"):
            hint = "(included in this package)"
        if self.cfg.token_protected:
            hint = "(already registered - leave as is)"
        ttk.Label(f, text=hint).grid(row=7, column=1, sticky="w", padx=10)

        self.v_start = tk.BooleanVar(value=True)
        self.v_desk = tk.BooleanVar(value=True)
        self.v_mount = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="Start the ASKAI bridge automatically when Windows starts",
                        variable=self.v_start).grid(row=8, column=0, columnspan=3, sticky="w", padx=10)
        ttk.Checkbutton(f, text="Create a desktop shortcut", variable=self.v_desk).grid(
            row=9, column=0, columnspan=3, sticky="w", padx=10)
        ttk.Checkbutton(f, text="DOSBox starts on drive E: = TASM folder (mount e, e:, path - backup kept)",
                        variable=self.v_mount).grid(row=10, column=0, columnspan=3, sticky="w", padx=10)

        self.log = scrolledtext.ScrolledText(f, width=80, height=10, state="disabled", font=("Consolas", 9))
        self.log.grid(row=11, column=0, columnspan=3, pady=8)
        self.btn = ttk.Button(f, text="Install", command=self.install)
        self.btn.grid(row=12, column=2, sticky="e")
        ttk.Button(f, text="Cancel", command=self.destroy).grid(row=12, column=1, sticky="e")

        run_bg(lambda: (detect_tasm_dirs(), detect_dosbox()), self._detected)
        self.grab_set()

    def say(self, msg: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _detected(self, res, err):
        tasms, dosboxes = res or ([], [])
        if self.cfg.tasm_dir and self.cfg.tasm_dir not in tasms:
            tasms.insert(0, self.cfg.tasm_dir)
        self.tasm["values"] = tasms
        if tasms:
            self.tasm.set(self.cfg.tasm_dir or tasms[0])
        self.dosbox["values"] = dosboxes
        if self.cfg.dosbox_exe or dosboxes:
            self.dosbox.set(self.cfg.dosbox_exe or dosboxes[0])
        self.say(f"Found TASM folder(s): {', '.join(tasms) or 'none - use Browse...'}")
        self.say(f"Found DOSBox: {', '.join(dosboxes) or 'none (optional, used for TASM checks)'}")
        self.validate_tasm()

    def validate_tasm(self) -> bool:
        d = self.tasm.get().strip()
        if not d:
            self.tasm_status.configure(text="Select the folder that contains TASM.EXE")
            return False
        t, l = is_tasm_dir(d), has_tlink(d)
        self.tasm_status.configure(text=f"TASM.EXE: {'found' if t else 'MISSING'}    "
                                        f"TLINK.EXE: {'found' if l else 'MISSING'}")
        return t and l

    def browse_tasm(self):
        d = filedialog.askdirectory(title="Select the folder that contains TASM.EXE")
        if d:
            self.tasm.set(os.path.normpath(d))
            self.validate_tasm()

    def browse_dosbox(self):
        f = filedialog.askopenfilename(title="Select DOSBox.exe", filetypes=[("DOSBox", "*.exe")])
        if f:
            self.dosbox.set(os.path.normpath(f))

    def install(self):
        if not self.validate_tasm():
            messagebox.showerror("ASKAI Setup", "TASM.EXE and TLINK.EXE must be in the selected folder.", parent=self)
            return
        try:
            url = check_url(self.url.get())
        except BackendError as e:
            messagebox.showerror("ASKAI Setup", str(e), parent=self)
            return
        code = self.code.get().strip()   # may be empty: open-enrollment servers need none
        self.btn.configure(state="disabled")
        tasm, dosbox = self.tasm.get().strip(), self.dosbox.get().strip()
        opts = (self.v_start.get(), self.v_desk.get(), self.v_mount.get())
        run_bg(lambda: self._do_install(url, code, tasm, dosbox, *opts), self._installed)

    def _do_install(self, url, code, tasm, dosbox, start, desk, mount):
        return do_install(self.cfg, url, code, tasm, dosbox, start, desk, mount)

    def _installed(self, steps, err):
        return _WizardUI._installed_ui(self, steps, err)


def do_install(cfg, url, code, tasm, dosbox, start, desk, mount) -> list[str]:
    """All install steps (shared by the wizard and silent --install)."""
    steps = []
    steps.append(f"Server: {BackendClient(url).health().get('service')} OK ({url})")
    if (not cfg.token_protected or cfg.backend_url != url
            or (code and code != load_defaults().get("enroll_code"))):
        r = BackendClient(url).enroll(code, platform.node() or "PC")
        cfg.client_id = r["client_id"]
        cfg.set_token(r["token"])
        cfg.device_name = platform.node()
        steps.append(f"Enrolled this computer as {cfg.client_id} (own identity)")
    cfg.backend_url, cfg.tasm_dir, cfg.dosbox_exe = url, tasm, dosbox
    steps.append(ops.install_dos_client(tasm))
    exe = ops.install_manager_copy()
    steps.append(f"Manager installed: {exe}")
    save_config(cfg)
    steps.append("Settings saved (token protected with Windows DPAPI)")
    steps += ["Created: " + s for s in ops.create_shortcuts(start, desk)]
    if mount and dosbox:
        steps.append(ops.add_dosbox_autoexec(dosbox, tasm))
    if start:   # start the background bridge right away
        t, a, w = ops.launch_command(headless=True)
        subprocess.Popen([t] + a.split(), cwd=w, creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        steps.append("Bridge started in the background")
    return steps


class _WizardUI:
    def _installed_ui(self, steps, err):
        if err:
            self.btn.configure(state="normal")
            self.say(f"FAILED: {err}")
            messagebox.showerror("ASKAI Setup", f"Setup failed:\n{err}", parent=self)
            return
        for s in steps:
            self.say("OK  " + s)
        self.say("")
        self.say("Done! In DOSBox type:   mount e " + self.tasm.get() + "   then   e:   then   ASKAI")
        messagebox.showinfo("ASKAI Setup", "ASKAI is installed.\n\nIn DOSBox:\n  mount e " + self.tasm.get() +
                            "\n  e:\n  ASKAI", parent=self)
        self.on_done()
        self.destroy()


# ======================================================================
#  Manager window
# ======================================================================
class Manager(tk.Tk):
    def __init__(self, force_setup: bool = False):
        super().__init__()
        self.title(f"ASKAI Manager {VERSION}")
        self.geometry("900x600")
        self.cfg = load_config()
        self.bridge = Bridge(self.cfg)
        self.bridge.on_event = lambda rec: self.after(0, self.refresh_history)
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)
        self.tab_status(nb)
        self.tab_ask(nb)
        self.tab_history(nb)
        self.tab_settings(nb)
        self.tab_trouble(nb)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        if force_setup or not self.cfg.is_ready():
            self.after(200, self.open_setup)
        else:
            self.start_bridge()
        self.after(500, self.tick)

    # ------------------------------------------------------------ status
    def tab_status(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="Status")
        self.st = {}
        rows = ["Bridge", "Server", "This computer", "Usage", "TASM folder", "Shared folder", "DOSBox"]
        for i, r in enumerate(rows):
            ttk.Label(f, text=r + ":", font=("Segoe UI", 10, "bold")).grid(row=i, column=0, sticky="nw", pady=3)
            lbl = ttk.Label(f, text="-", wraplength=640, justify="left")
            lbl.grid(row=i, column=1, sticky="w", pady=3, padx=8)
            self.st[r] = lbl
        b = ttk.Frame(f)
        b.grid(row=len(rows), column=0, columnspan=2, sticky="w", pady=12)
        ttk.Button(b, text="Start bridge", command=self.start_bridge).pack(side="left", padx=3)
        ttk.Button(b, text="Stop bridge", command=self.stop_bridge).pack(side="left", padx=3)
        ttk.Button(b, text="Test connection", command=self.test_connection).pack(side="left", padx=3)
        ttk.Button(b, text="Open TASM folder", command=self.open_tasm).pack(side="left", padx=3)
        ttk.Button(b, text="Setup...", command=self.open_setup).pack(side="left", padx=3)
        ttk.Label(f, text="How to use: in DOSBox type   mount e <TASM folder>   e:   ASKAI\n"
                          "Keep this bridge running (it also starts automatically at logon if selected in setup).",
                  foreground="#444").grid(row=len(rows) + 1, column=0, columnspan=2, sticky="w")

    def tick(self):
        if self.bridge.thread and self.bridge.thread.is_alive():
            bs = f"running in this window - {self.bridge.requests_served} request(s) served"
        else:
            age = heartbeat_age()
            bs = ("running in the background" if age is not None and age < 8
                  else f"STOPPED  ({self.bridge.status})")
        if self.bridge.last_error:
            bs += f"\nlast error: {self.bridge.last_error[:200]}"
        self.st["Bridge"].configure(text=bs)
        self.st["TASM folder"].configure(text=self.cfg.tasm_dir or "(not configured)")
        self.st["Shared folder"].configure(text=str(self.cfg.comm_dir) if self.cfg.tasm_dir else "-")
        self.st["DOSBox"].configure(text=self.cfg.dosbox_exe or "(not found - TASM checks disabled)")
        self.st["This computer"].configure(text=self.cfg.client_id or "(not enrolled)")
        self.after(1500, self.tick)

    def test_connection(self):
        self.st["Server"].configure(text="testing...")
        cfg = self.cfg

        def work():
            h = BackendClient(cfg.backend_url).health()
            me = BackendClient(cfg.backend_url, cfg.token).me() if cfg.token else None
            return h, me

        def done(r, e):
            if e:
                self.st["Server"].configure(text=f"ERROR: {e}")
                return
            h, me = r
            prov = ", ".join(k for k, v in (h.get("providers") or {}).items() if v)
            self.st["Server"].configure(text=f"OK - {cfg.backend_url}  (providers: {prov})")
            if me:
                lim = me.get("limits", {})
                self.st["Usage"].configure(text=f"today {lim.get('used_today')}/{lim.get('per_day')}   "
                                                f"month {lim.get('used_month')}/{lim.get('per_month')}   "
                                                f"max {lim.get('per_minute')}/minute")
        run_bg(work, done)

    def start_bridge(self):
        self.cfg = load_config()
        self.bridge.reload_config(self.cfg)
        if not self.cfg.is_ready():
            return
        age = heartbeat_age()
        if not self.bridge.start() and (age is None or age > 30):
            self.bridge.last_error = ("another ASKAI process holds the bridge lock but is not "
                                      "responding - end ASKAI in Task Manager")
        self.test_connection()

    def stop_bridge(self):
        self.bridge.stop()

    def open_tasm(self):
        if self.cfg.tasm_dir:
            os.startfile(self.cfg.tasm_dir)

    def open_setup(self):
        SetupWizard(self, on_done=self.after_setup)

    def after_setup(self):
        self.cfg = load_config()
        self.bridge.stop()
        self.bridge = Bridge(self.cfg)
        self.bridge.on_event = lambda rec: self.after(0, self.refresh_history)
        self.start_bridge()
        self.load_settings_fields()

    # --------------------------------------------------------------- ask
    def tab_ask(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text="Ask (Arabic / English)")
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Mode:").pack(side="left")
        self.ask_mode = ttk.Combobox(top, values=[f"{m} - {d}" for m, d in MODES], width=30, state="readonly")
        self.ask_mode.current(0)
        self.ask_mode.pack(side="left", padx=5)
        self.ask_btn = ttk.Button(top, text="Send", command=self.ask)
        self.ask_btn.pack(side="left", padx=5)
        ttk.Label(f, text="Question or code (Arabic is fully supported here):").pack(anchor="w", pady=(6, 0))
        self.ask_in = scrolledtext.ScrolledText(f, height=8, font=("Segoe UI", 11), wrap="word")
        self.ask_in.pack(fill="x")
        ttk.Label(f, text="Answer:").pack(anchor="w", pady=(6, 0))
        self.ask_out = scrolledtext.ScrolledText(f, font=("Consolas", 10), wrap="word")
        self.ask_out.pack(fill="both", expand=True)
        self.gui_history: list[dict] = []

    def ask(self):
        text = self.ask_in.get("1.0", "end").strip()
        if not text:
            return
        mode = self.ask_mode.get().split(" ")[0]
        files = []
        if mode in ("EXPLAIN", "DEBUG", "TRACE", "REGS"):
            files = [{"role": "source", "name": "CODE.ASM", "content": text}]
            text = ""
        payload = {"mode": mode, "channel": "gui", "question": text, "files": files,
                   "history": self.gui_history[-12:]}
        self.ask_btn.configure(state="disabled")
        self.ask_out.delete("1.0", "end")
        self.ask_out.insert("end", "Waiting for the AI...")
        cfg = self.cfg
        t0 = time.time()

        def done(r, e):
            self.ask_btn.configure(state="normal")
            self.ask_out.delete("1.0", "end")
            if e:
                self.ask_out.insert("end", f"ERROR: {e}")
                return
            ans = r.get("answer", "")
            self.ask_out.insert("end", ans + f"\n\n[{r.get('provider')}/{r.get('model')}]")
            self.gui_history += [{"role": "user", "content": (text or files[0]["content"])[:3000]},
                                 {"role": "assistant", "content": ans[:3000]}]
            self.bridge._append_history({"ts": time.time(), "id": "GUI", "mode": mode, "file": "",
                                         "question": text or files[0]["content"][:2000], "answer": ans,
                                         "ok": True, "provider": r.get("provider"), "model": r.get("model"),
                                         "ms": int((time.time() - t0) * 1000), "channel": "gui"})
            self.refresh_history()
        run_bg(lambda: BackendClient(cfg.backend_url, cfg.token).ask(payload), done)

    # ----------------------------------------------------------- history
    def tab_history(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text="Recent requests")
        cols = ("time", "from", "mode", "file", "result", "model", "ms")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", height=10)
        for c, w in zip(cols, (130, 50, 80, 110, 70, 230, 60)):
            self.tree.heading(c, text=c)
            self.tree.column(c, width=w, anchor="w")
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self.show_record)
        self.hist_text = scrolledtext.ScrolledText(f, font=("Consolas", 10), wrap="word")
        self.hist_text.pack(fill="both", expand=True, pady=(6, 0))
        self.records: list[dict] = []
        self.refresh_history()

    def refresh_history(self):
        self.records = list(reversed(read_history(200)))
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.records):
            self.tree.insert("", "end", iid=str(i), values=(
                time.strftime("%Y-%m-%d %H:%M", time.localtime(r.get("ts", 0))), r.get("channel", "dos"),
                r.get("mode"), r.get("file") or "", "OK" if r.get("ok") else "ERROR",
                f"{r.get('provider') or ''}/{r.get('model') or ''}", r.get("ms", "")))

    def show_record(self, _e=None):
        sel = self.tree.selection()
        if not sel:
            return
        r = self.records[int(sel[0])]
        self.hist_text.delete("1.0", "end")
        self.hist_text.insert("end", f"QUESTION ({r.get('mode')} {r.get('file') or ''}):\n{r.get('question', '')}\n\n")
        self.hist_text.insert("end", "ANSWER:\n" + (r.get("answer") or r.get("error", "")))
        if r.get("saved"):
            self.hist_text.insert("end", "\n\n" + "\n".join(r["saved"]))

    # ---------------------------------------------------------- settings
    def tab_settings(self, nb):
        f = ttk.Frame(nb, padding=12)
        nb.add(f, text="Settings")
        self.e_tasm = ttk.Entry(f, width=60)
        self.e_dosbox = ttk.Entry(f, width=60)
        self.e_url = ttk.Entry(f, width=60)
        self.e_prov = ttk.Combobox(f, values=["", "gemini", "groq", "openrouter", "openai"], width=20)
        self.e_model = ttk.Entry(f, width=40)
        self.v_check = tk.BooleanVar(value=True)
        rows = [("TASM folder", self.e_tasm, self.browse_tasm), ("DOSBox.exe", self.e_dosbox, self.browse_dosbox),
                ("Server URL", self.e_url, None), ("Preferred provider", self.e_prov, None),
                ("Preferred model", self.e_model, None)]
        for i, (lbl, w, cmd) in enumerate(rows):
            ttk.Label(f, text=lbl + ":").grid(row=i, column=0, sticky="w", pady=4)
            w.grid(row=i, column=1, sticky="w", padx=6)
            if cmd:
                ttk.Button(f, text="Browse...", command=cmd).grid(row=i, column=2)
        self.prov_note = ttk.Label(f, text="Provider/model choice is only used if the server administrator "
                                           "allows it for this computer.", foreground="#555")
        self.prov_note.grid(row=5, column=1, sticky="w")
        ttk.Checkbutton(f, text="Check generated / corrected code with my real TASM (hidden DOSBox)",
                        variable=self.v_check).grid(row=6, column=1, sticky="w", pady=6)
        b = ttk.Frame(f)
        b.grid(row=7, column=1, sticky="w", pady=10)
        ttk.Button(b, text="Save", command=self.save_settings).pack(side="left", padx=3)
        ttk.Button(b, text="Show providers", command=self.show_providers).pack(side="left", padx=3)
        ttk.Button(b, text="Uninstall ASKAI...", command=self.uninstall).pack(side="left", padx=30)
        self.load_settings_fields()

    def load_settings_fields(self):
        c = self.cfg
        for w, v in ((self.e_tasm, c.tasm_dir), (self.e_dosbox, c.dosbox_exe), (self.e_url, c.backend_url),
                     (self.e_model, c.prefer_model)):
            w.delete(0, "end")
            w.insert(0, v or "")
        self.e_prov.set(c.prefer_provider or "")
        self.v_check.set(bool(c.extra.get("tasm_check", True)))

    def browse_tasm(self):
        d = filedialog.askdirectory(title="Select the folder that contains TASM.EXE")
        if d:
            self.e_tasm.delete(0, "end")
            self.e_tasm.insert(0, os.path.normpath(d))

    def browse_dosbox(self):
        p = filedialog.askopenfilename(title="Select DOSBox.exe", filetypes=[("DOSBox", "*.exe")])
        if p:
            self.e_dosbox.delete(0, "end")
            self.e_dosbox.insert(0, os.path.normpath(p))

    def save_settings(self):
        tasm = self.e_tasm.get().strip()
        if tasm and not (is_tasm_dir(tasm) and has_tlink(tasm)):
            messagebox.showerror("ASKAI", "TASM.EXE and TLINK.EXE were not found in that folder.")
            return
        try:
            url = check_url(self.e_url.get())
        except BackendError as e:
            messagebox.showerror("ASKAI", str(e))
            return
        c = self.cfg
        if tasm and os.path.normcase(tasm) != os.path.normcase(c.tasm_dir or ""):
            try:
                msg = ops.install_dos_client(tasm)
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("ASKAI", str(e))
                return
            messagebox.showinfo("ASKAI", msg)
        c.tasm_dir, c.dosbox_exe, c.backend_url = tasm, self.e_dosbox.get().strip(), url
        c.prefer_provider, c.prefer_model = self.e_prov.get().strip(), self.e_model.get().strip()
        c.extra["tasm_check"] = bool(self.v_check.get())
        save_config(c)
        self.bridge.reload_config(c)
        messagebox.showinfo("ASKAI", "Settings saved.")

    def show_providers(self):
        cfg = self.cfg

        def done(r, e):
            if e:
                messagebox.showerror("ASKAI", str(e))
                return
            conf = ", ".join(f"{k}: {'yes' if v else 'no'}" for k, v in r.get("configured", {}).items())
            messagebox.showinfo("ASKAI providers",
                                f"Configured on server: {conf}\n\nOrder used (fallback chain):\n  " +
                                "\n  ".join(r.get("chain", [])) +
                                f"\n\nThis computer may choose a model: {'yes' if r.get('can_select_model') else 'no'}")
        run_bg(lambda: BackendClient(cfg.backend_url, cfg.token).providers(), done)

    def uninstall(self):
        if not messagebox.askyesno("ASKAI", "Remove ASKAI from this computer?\n\nThis removes ASKAI.EXE and the "
                                            "ASKAI\\ folder from the TASM folder (your own files are kept), the "
                                            "shortcuts and the settings."):
            return
        self.bridge.stop()
        msgs = ops.uninstall_dos_client(self.cfg.tasm_dir) if self.cfg.tasm_dir else []
        ops.remove_shortcuts()
        ops.config_cleanup()
        messagebox.showinfo("ASKAI", "Uninstalled.\n" + "\n".join(msgs) +
                            f"\n\nYou may delete {ops.INSTALL_DIR} yourself.")
        self.destroy()

    # ------------------------------------------------------- troubleshoot
    def tab_trouble(self, nb):
        f = ttk.Frame(nb, padding=8)
        nb.add(f, text="Troubleshoot")
        b = ttk.Frame(f)
        b.pack(fill="x")
        ttk.Button(b, text="Run diagnostics", command=self.diagnose).pack(side="left", padx=3)
        ttk.Button(b, text="Open log folder", command=lambda: os.startfile(app_dir())).pack(side="left", padx=3)
        self.diag = scrolledtext.ScrolledText(f, font=("Consolas", 10))
        self.diag.pack(fill="both", expand=True, pady=6)

    def diagnose(self):
        cfg = self.cfg
        self.diag.delete("1.0", "end")
        self.diag.insert("end", "Running checks...\n")

        def work():
            out = [f"Windows: {windows_version()}", f"ASKAI Manager {VERSION}"]

            def chk(ok, label, hint=""):
                out.append(f"[{'OK' if ok else 'FAIL'}] {label}" + ("" if ok or not hint else f"\n       -> {hint}"))
            t = cfg.tasm_dir
            chk(bool(t) and is_tasm_dir(t), f"TASM.EXE in {t or '?'}", "Settings > TASM folder")
            chk(bool(t) and has_tlink(t), "TLINK.EXE present", "copy TLINK.EXE into the TASM folder")
            chk(bool(t) and (Path(t) / "ASKAI.EXE").is_file(), "ASKAI.EXE installed in TASM folder",
                "run Setup again ('DOSBox cannot find ASKAI')")
            comm_ok = False
            if t:
                try:
                    cfg.comm_dir.mkdir(exist_ok=True)
                    p = cfg.comm_dir / "WTEST.TMP"
                    p.write_text("x")
                    p.unlink()
                    comm_ok = True
                except OSError:
                    pass
            chk(comm_ok, f"communication folder writable: {cfg.comm_dir if t else '?'}",
                "check folder permissions / antivirus")
            age = heartbeat_age()
            alive = (self.bridge.thread and self.bridge.thread.is_alive()) or (age is not None and age < 8)
            chk(bool(alive), "bridge running", "Status > Start bridge")
            chk(bool(cfg.dosbox_exe) and Path(cfg.dosbox_exe).is_file(), f"DOSBox: {cfg.dosbox_exe or '-'}",
                "optional: needed only for automatic TASM checks")
            try:
                h = BackendClient(cfg.backend_url).health()
                chk(True, f"server reachable: {cfg.backend_url}")
                chk(any((h.get("providers") or {}).values()), "server has an AI provider configured",
                    "administrator must set a provider API key")
            except BackendError as e:
                chk(False, f"server reachable: {cfg.backend_url}  ({e})",
                    "check internet connection / firewall / server URL")
            try:
                me = BackendClient(cfg.backend_url, cfg.token).me()
                lim = me.get("limits", {})
                chk(True, f"this computer is authorized ({me.get('client_id')})")
                chk(lim.get("left_today", 1) > 0, f"daily quota left: {lim.get('left_today')}",
                    "limit reached - wait until tomorrow")
            except BackendError as e:
                chk(False, f"authorization: {e}", "Setup... and enroll again")
            out.append("\nIn DOSBox:   mount e " + (t or "<TASM folder>") + "   e:   ASKAI")
            return out
        run_bg(work, lambda r, e: (self.diag.delete("1.0", "end"),
                                   self.diag.insert("end", "\n".join(r) if r else f"ERROR: {e}")))

    # ------------------------------------------------------------- close
    def on_close(self):
        running_here = self.bridge.thread and self.bridge.thread.is_alive()
        if running_here and messagebox.askyesno(
                "ASKAI", "Keep the ASKAI bridge running in the background so ASKAI works in DOSBox?"):
            self.bridge.stop()
            t, a, w = ops.launch_command(headless=True)
            subprocess.Popen([t] + a.split(), cwd=w, creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        else:
            self.bridge.stop()
        self.destroy()


def headless() -> int:
    setup_logging(console=False)
    b = Bridge(load_config())
    if not b.start():
        return 0          # already running
    try:
        while b.thread and b.thread.is_alive():
            time.sleep(2)
    finally:
        b.stop()
    return 0


def silent_install(argv) -> int:
    r"""ASKAI-Setup.exe --install --tasm C:\TASM [--code ENR-..] [--backend URL]
                     [--dosbox PATH] [--no-startup] [--no-desktop] [--no-mount]
    Result is written to %APPDATA%\ASKAI\install.log (exit code 0 = success)."""
    import argparse
    ap = argparse.ArgumentParser(prog="ASKAI-Setup --install")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--tasm")
    ap.add_argument("--code", default="")
    ap.add_argument("--backend")
    ap.add_argument("--dosbox")
    ap.add_argument("--no-startup", action="store_true")
    ap.add_argument("--no-desktop", action="store_true")
    ap.add_argument("--mount", action="store_true")      # the default now; kept for old scripts
    ap.add_argument("--no-mount", action="store_true")
    a = ap.parse_args(argv)
    log_path = app_dir() / "install.log"
    lines = [time.strftime("%Y-%m-%d %H:%M:%S") + f" silent install, {windows_version()}"]
    try:
        cfg = load_config()
        defaults = load_defaults()
        tasm = a.tasm or cfg.tasm_dir or next(iter(detect_tasm_dirs()), "")
        if not (tasm and is_tasm_dir(tasm) and has_tlink(tasm)):
            raise RuntimeError(f"TASM.EXE/TLINK.EXE not found in {tasm or '(no folder detected)'}; use --tasm")
        dosbox = a.dosbox or cfg.dosbox_exe or next(iter(detect_dosbox()), "")
        url = check_url(a.backend or defaults.get("backend_url") or cfg.backend_url)
        code = a.code or defaults.get("enroll_code", "")
        lines += ["OK  " + x for x in do_install(cfg, url, code, os.path.abspath(tasm), dosbox,
                                                 not a.no_startup, not a.no_desktop, not a.no_mount)]
        rc = 0
    except Exception as e:  # noqa: BLE001
        lines.append(f"FAILED: {e}")
        rc = 1
    log_path.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
    if sys.stdout:
        print(chr(10).join(lines))
    return rc


def main() -> int:
    if "--install" in sys.argv:
        return silent_install(sys.argv[1:])
    if "--headless" in sys.argv:
        return headless()
    setup_logging(console=False)
    app = Manager(force_setup="--setup" in sys.argv)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
