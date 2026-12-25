# ASKAI – 8086 Assembly AI Assistant for DOSBox + TASM

Type `tasm1` inside DOSBox, ask in English (or Arabic written in Latin letters),
and get an answer checked against 8086 rules, right next to your TASM work.

**Download:** [ASKAI-Package.zip](https://github.com/mahmoudazeezeh/askai-backend/releases/latest)
→ unzip → run `ASKAI-Setup.exe` → *Install*. No Python, no API key, no build needed.
Setup makes DOSBox start on `E:\` (your TASM folder), so you only type:

```
tasm1
```

| Command (after `tasm1`, prompt `> `) | What it does |
|---|---|
| `asksolve` | type the exercise (many lines), an empty line sends it → complete TASM program |
| `askdraw` | describe a drawing, one shape per line → mode 12h graphics program |
| `depask FILE.ASM [notes]` | corrected copy of your program (`FILEn.ASM`) |
| `exit` or ESC | clears the screen and returns to DOS (ESC works while typing, waiting or paging) |

`tasm1 depask lab3.asm` runs one command and returns. Drawing shorthand (screen 640×480, `(0,0)`
top-left, centre `320,240`): `pixel X,Y C`, `hline Y X1..X2 C`, `vline X Y1..Y2 C`,
`line X1,Y1 X2,Y2 C`, `rect X1,Y1 X2,Y2 C [fill]`, `circle CX,CY R C`, `axes C`,
`plot y=EXPR x=A..B C`, `move C trail|notrail`. Ranges include both ends.

The full menu is still there: type `ASKAI`.

```
========================================
          ASKAI - 8086 ASSISTANT
========================================
1. Ask an Assembly Question
2. Solve a Programming Exercise
3. Explain ASM File
4. Debug ASM File
5. Trace Instructions
6. Calculate Registers and FLAGS
7. Generate Assembly Code
8. Conversation History
9. Exit
```

Command line: `ASKAI HELP`, `ASKAI EXPLAIN FILE.ASM`, `ASKAI DEBUG FILE.ASM [ERR.TXT]`,
`ASKAI SOLVE ...`, `ASKAI TRACE FILE.ASM|code`, `ASKAI REGS code`, `ASKAI GENERATE ...`,
`ASKAI HISTORY`, or `ASKAI <any question>`.

**Strict code-only mode**: when you ask ASKAI to write, generate or modify code (menu 7,
menu 2 programming exercises, or "write a program…" in menu 1), the answer is only the complete
TASM program. It has no comments, explanation or Markdown, and asks one `CLARIFY:` question if
essential information is missing. ASKAI adds one status line under it (`Saved: E:\FILE.ASM
TASM/TLINK check: OK`). If TASM reports errors, the code is sent back once for an automatic fix.
Explanations, traces, debugging and FLAGS questions are answered normally.

**No enrollment code (this version)**: `ASKAI_OPEN_ENROLLMENT=1` on the backend lets each computer
register automatically. Each one still gets its own token and limits, and new registrations
are throttled per IP. If a token stops working, the bridge re‑registers by itself.

**House coding style**: generated and corrected code follows the course lab reference
`backend/reference/LAB_REFERENCE.md` (25 worked examples and the writing rules). The code modes
(solve, draw, fix, debug, generate) send the whole reference to the model; other modes get a short
style summary. Without that file the server falls back to `backend/style_examples/`.

**AI provider**: OpenRouter (`openrouter/free`) first, then Gemini, Groq and OpenAI. Each is used
only when its key is set on the server (`ASKAI_OPENROUTER_API_KEY`, `ASKAI_GEMINI_API_KEY`, …).
On this computer: `py scripts\use_openrouter.py` asks for the key and restarts the local server.
On Render: add the key under *Environment* in the dashboard.

Arabic user guide: [README_AR.md](README_AR.md)

## Architecture

```
 DOSBox (16-bit)                 Windows PC                         Server (HTTPS)
┌──────────────────┐  files  ┌──────────────────────────┐  HTTPS  ┌──────────────────────┐   ┌────────┐
│ ASKAI.EXE        │ ──────▶ │ ASKAI Manager / bridge   │ ──────▶ │ ASKAI backend        │──▶│ Gemini │
│ (8086 asm, TASM) │ REQ.TXT │ - reads REQ.TXT          │ device  │ - device tokens      │   │ Groq   │
│ menu, paging,    │ ◀────── │ - adds your .ASM (r/o)   │ token   │ - rate/daily/monthly │   │ OpenRtr│
│ command line     │ RESP.TXT│ - DOS text, saves _F.ASM │         │   limits, usage      │   │ OpenAI │
└──────────────────┘         │ - TASM check (hidden     │ ◀────── │ - prompts, fallback, │◀──└────────┘
   E:\ASKAI\  =  C:\TASM\ASKAI\  DOSBox runs real TASM)  │         │   self-check         │
                             └──────────────────────────┘         └──────────────────────┘
                                no API key here                    provider keys ONLY here
```

* **DOS client** (`dos_client/source/ASKAI.ASM`): a real 16‑bit MZ executable (11 KB), written in 8086
  assembly and built with *your* TASM 2.02 + TLINK. It runs in DOSBox 0.74.
* **Shared‑folder protocol**: DOSBox can't use Windows networking, so the client writes `REQ.TMP`,
  renames it to `REQ.TXT`, and waits for `RESP.TXT`, matching it by a unique 8‑hex request ID. Both sides
  publish files with an atomic rename, so neither ever reads a half‑written file. Answers from earlier
  requests are ignored. There's a 10 s pickup timeout (bridge not running), a 300 s overall timeout,
  and ESC cancels.
* **Windows bridge + Manager** (`windows_bridge/`, `windows_gui/`): one exe (`ASKAI-Setup.exe`) that
  works as setup wizard, management GUI and background bridge (`--headless`, started at logon).
* **Central backend** (`backend/`): Python standard library only (no pip packages), SQLite storage, and
  provider‑independent routing.
* **Accuracy**: an instructor system prompt with 8086 rules (defined / undefined / unaffected flags,
  operand rules, no 186+ instructions), a fixed answer structure for each mode, a second "re‑verify
  every value" pass for TRACE/REGS, and **real TASM verification**: corrected or generated code is
  assembled, linked and test‑run with your own TASM in a hidden DOSBox. The answer shows TASM's actual
  errors or the program's actual output.

## Quick start (this computer – already done)

| Step | Command |
|---|---|
| Backend | starts hidden at logon (Startup shortcut "ASKAI Backend" → `scripts\backend_service.pyw`, log in `%LOCALAPPDATA%\ASKAI-Backend\backend.log`); manual: `scripts\start_backend_local.bat` |
| Bridge | starts at logon (Startup shortcut), or *ASKAI Manager* on the desktop |
| DOSBox | starts on `E:\` (autoexec) → `tasm1` |

## Install on another computer (≈ 2 minutes)

The ready package uses the shared server `https://askai-backend-r3bk.onrender.com` (open
enrollment), so on another PC you only download the zip from Releases and run **ASKAI-Setup.exe**.
To use your own server instead:

1. Deploy the backend once (see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)) and create an enrollment code:
   `scripts\admin.bat create-enroll-code "Lab PCs" --uses 40 --days 60`
2. Build the package with that URL and code:
   `scripts\build_all.bat C:\TASM https://askai.example.com ENR-xxxx`
3. Copy `dist\ASKAI-Package\` (or the zip) to the PC and run **ASKAI-Setup.exe** → *Install*.
   The target PC doesn't need Python, an API key, or a compiler.
   Silent install for labs: `ASKAI-Setup.exe --install --tasm D:\TASM`

## Project layout

```
dos_client/source/ASKAI.ASM        16-bit DOS client (TASM)
dos_client/ASKAI.EXE               built executable
dos_client/build_scripts/          build_dos_client.bat (TASM inside headless DOSBox)
windows_bridge/                    config (detection, DPAPI), communication (protocol),
                                   backend_client, tasm_check, main (bridge service)
windows_gui/                       manager.py (wizard + GUI), installer_ops.py
backend/                           main (HTTP API), authentication, rate_limiter,
                                   usage_tracking, prompts, admin CLI, providers/
installer/                         client_defaults.json, README-INSTALL.txt
scripts/                           build_all, build_package.py, start_backend_local, admin, run_tests
tests/                             unit + HTTP tests (87)
docs/                              DEPLOYMENT.md, TROUBLESHOOTING.md, TESTING.md
Dockerfile                         backend container
```

## Limitations (honest)

* **Arabic script can't be shown in DOSBox 0.74** (code page 437, and no Arabic keyboard layout or
  CP864). In DOS you can ask in English or Arabizi (`shou ya3ni MOV?`); answers are plain ASCII, and any
  Arabic text is replaced by a pointer to the Manager. Real Arabic works in the Manager's
  **Ask (Arabic / English)** tab.
* AI answers can still be wrong. The re‑verify pass and the TASM check reduce this, but they're no
  guarantee. The TASM check proves that code assembles, links and what it prints with no keyboard
  input. It doesn't prove the logic is right.
* Free tiers change often: Gemini free quotas, model names (`gemini-2.5-flash` was already retired for
  new keys) and Groq/OpenRouter free models. The model chain is set on the server, so no client rebuild
  is needed.
* `tasm1` and `ASKAI` live in `E:\`. Setup adds `SET PATH=Z:\;E:\` to the DOSBox autoexec so
  they work from sub‑folders too.
* The free Render server sleeps after ~15 minutes without use; the first question then waits
  about a minute while it wakes up.
* The setup exe isn't code‑signed, so SmartScreen shows "More info → Run anyway".
