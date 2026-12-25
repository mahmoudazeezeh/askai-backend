# Test report (2026‑11‑17, Windows 11 build 26300, DOSBox 0.74‑3, TASM 2.02 / TLINK 2.0)

## Automated (`scripts\run_tests.bat`): 32 tests, all passing
Protocol parsing; rejection of malformed requests; DOS→host path mapping (any drive letter, `..`
confined to the TASM folder, other drives refused); ASCII conversion with Arabic placeholder;
78‑column wrapping; code extraction; `NAME_F.ASM` never overwrites anything and never equals the
original; `AInnn.ASM` numbering; atomic response publish; provider router retry, fallback, auth
skip and quota reporting; HTTP: health exposes no secrets, 401 without/with a bad token, admin
403, enrollment code max uses and invalid code, unique token per device, per‑minute and daily
limits (429), disabled client (403), request too large (413), bad input (400), provider quota →
503 with a friendly message and no charge to the student, self‑check double call, model
preference only with permission, brute‑force IP block, runtime chain change.

## Live tests (real components)

| Test | Result |
|---|---|
| Build ASKAI.EXE with the user's TASM + TLINK in headless DOSBox | ✅ 0 errors / 0 warnings, 11,410‑byte MZ exe; rebuild is byte‑identical |
| `ASKAI HELP`, `ASKAI /?` in DOSBox | ✅ |
| No bridge running → clear error after 10 s, request file removed | ✅ |
| DOSBox → bridge → backend → **Gemini** (`gemini-3.5-flash`) | ✅ REGS, EXPLAIN, ASK, TRACE, SOLVE, DEBUG |
| Accuracy spot checks (verified by hand) | ✅ `MOV AL,7FH / ADD AL,1` → AL=80H CF0 PF0 AF1 ZF0 SF1 OF1; 7‑instruction PUSH/SHL/POP/XCHG/SUB trace → AX=2DEFH, BX=1234H, flags correct |
| Interactive menu driven via stdin (2 → 4 → 8 → 9) | ✅ SOLVE saved `AI001.ASM`, DEBUG saved `BUG_F.ASM`, HISTORY lists both turns |
| Original file never modified | ✅ `cmp` identical (BUG.ASM, WFTEST.ASM) |
| TASM check of AI code (hidden DOSBox, real TASM) | ✅ buggy code → TASM's real errors; fixed code → assembled, ran, output `HELLO`; generated code → output `7` |
| Arabizi question (`shou ya3ni INT 21H function 09H`) | ✅ answered in English, pure ASCII |
| Questions containing `?` | ✅ |
| Long answer pagination (`/P`) | ✅ `-- More --` every 22 lines, 100‑line answer |
| Multiple consecutive requests, one session | ✅ (>10 requests) |
| Packaged `ASKAI-Setup.exe --install` into the real `C:\tasm` | ✅ enrolled, shortcuts, startup entry, background bridge |
| Upgrade re‑install (already enrolled) | ✅ `ASKAI.EXE already up to date` |
| Existing TASM files after everything | ✅ SHA‑1 of all 67 original files unchanged; only `ASKAI.EXE` and `ASKAI\` added |
| User workflow `TASM` / `TLINK` still works | ✅ (on a copy of FUN.ASM) |
| Packaged GUI starts (frozen exe) | ✅ process alive, no errors in the log |
| OpenAI key with no credits → quota message | ✅ `provider_quota`, HTTP 503 |
| Invalid Gemini key → admin message | ✅ `provider_auth` |
| Nonexistent model → falls back to next model | ✅ |
| Revoked client | ✅ `disabled by the administrator` |
| Backend down → DOS message | ✅ `Cannot reach the ASKAI server…` |
| `http://` to a remote host refused (HTTPS enforced) | ✅ |
| No API key anywhere in package/project files | ✅ grep of exe, json and project |

## Strict code-only mode (added 2026-11-17), tested with the installed build

| Test | Result |
|---|---|
| Unit tests: comment stripping keeps `;` inside strings, COMMENT blocks, fences + prose removed, CLARIFY detection, explanations never cut, TASM‑error auto‑repair (once), compact status line | ✅ 44/44 automated tests pass |
| Menu 7 / `ASKAI GENERATE …` (live Gemini) | ✅ bare code only: 0 comments, 0 fences, no prose; `'HELLO; WORLD'` kept intact; TASM/TLINK check OK |
| Menu 2 SOLVE with a programming exercise (digits 0–9, 5!) | ✅ code only, TASM check OK, logic correct (prints 120) |
| Vague request "Write a program" | ✅ one CLARIFY question, no code guessed |
| Explanation requests (menu 1 JA vs JG, EXPLAIN, DEBUG, TRACE, REGS) | ✅ normal explanations; DEBUG still saves `WF_F.ASM`, original unchanged |
| Accuracy: `MOV AX,0FFFFH / ADD AX,1` | ✅ AX=0000H CF1 PF1 AF1 ZF1 SF0 OF0 (answered by the fallback model `gemini-flash-lite-latest` while the primary model was busy) |
| Accuracy: `MOV AL,5 / MOV BL,3 / MUL BL` | ✅ AX=000FH |
| All 67 original files in C:\tasm after the full regression | ✅ unchanged (SHA‑1) |

## Pre-release investigation (2026‑11‑17)

**Empty `M.TXT`: root cause found, test‑harness bug, not ASKAI.** Right after DOSBox, the
analysis step ran `tr -d '\r' < M.TXT > m.txt`. Windows file names are case‑insensitive, so
`m.txt` *is* `M.TXT`, and the shell truncates it before `tr` reads it. Reproduced 3/3: ASKAI
wrote 909 bytes every time, and the command reduced it to 0. With a different output name
(control run) the file stays intact. This also explains "1 of 4": only that run used the
same‑name command. The earlier missing `R1.TXT` had a similar harness cause: an argument ending
in `\` (`-c "cd \"`) escaped the closing quote when bash passed it to Windows. No change was made
to ASKAI.

**Intermittent test failure found while re‑testing: real server bug, fixed.**
`test_unauthorized` failed 4 times in 20 runs with `ConnectionAbortedError`. The backend answered
401 before reading the request body; closing a socket with unread data makes Windows send a
TCP reset, so a client could get "connection aborted" instead of the clear "not enrolled"
message. Fix: `do_POST` now always reads the size‑limited body first. After the fix: 0 failures
in 25 runs.

**API key security audit** (`py scripts\security_audit.py`, scans for each secret in plain,
UTF‑16 and base64 form without printing it): project, `ASKAI.EXE` + exchange folder, installer
(`dist`), installed manager, client config/logs/history, backend logs + database, DOSBox
config → **all clean**. Provider keys exist only in `%LOCALAPPDATA%\ASKAI-Backend\backend.env`
(ACL: current user only). The device token is stored as a DPAPI blob (no plain token on disk).
Gemini's key is sent in a header, never in a URL. New: provider error texts and every backend
log line are redacted (`sk-…`, `AIza…`, `AQ.…`, `gsk_…`, `Bearer …`, and the exact configured
secrets), with tests. Outside ASKAI, the keys pasted into the chat are present in Claude Code's
own session file (`%USERPROFILE%\.claude\projects\…`), so **rotate both keys**.

**Real‑world check (`scripts\final_check.bat`) found a logic bug in generated code.** While the
free quota of `gemini-3.5-flash` and `gemini-flash-latest` was exhausted, the fallback
`gemini-flash-lite-latest` generated a program that assembled cleanly but printed
`1 1 0 / . - , + *` instead of `1 2 3 4 5 6 7 8 9`. New: the **run check**. The bridge shows
the AI the program's REAL output (hidden DOSBox run) and asks it to confirm or correct the
program (at most 2 corrections, re‑verified with TASM). With the weak model the result was still
wrong, and ASKAI correctly reported `Run check: output NOT confirmed - test it` instead of a
false OK. 7 unit tests cover this (including "INCORRECT" not being read as "CORRECT").
Because checks add requests, the default per‑minute limit was raised from 6 to 15.

**Arabic**: Arabizi in DOSBox → answered (ASCII). Real Arabic script via the Manager channel →
answered in Arabic (702 Arabic letters).

## Not yet tested (needs other hardware or accounts)

* Installation on a **clean** Windows PC without Python. The exe is a self‑contained PyInstaller
  build, but it was only run on the development PC, which has Python installed.
* A real HTTPS deployment (Caddy / Fly / tunnel). Only the local `http://127.0.0.1` backend was
  tested; TLS code paths are standard‑library only.
* Groq and OpenRouter live calls (no keys yet). They use the same OpenAI‑compatible adapter that was
  exercised live against OpenAI (the quota error).
* The GUI was only smoke‑tested (starts without errors). The wizard's buttons weren't clicked by
  automation; the silent install runs the same `do_install()` code.
* Windows 10 (only Windows 11 available).

## No-code registration + house style (2026‑11‑17)

| Test | Result |
|---|---|
| Unit tests: open enrollment on/off, each device its own token, per‑IP throttle (429), wrong code still rejected, style examples in prompt, editable style folder | ✅ 57/57 |
| Fresh profile `ASKAI-Setup.exe --install` with **no code** | ✅ registered as a new client automatically |
| Generated program style (live, DOSBox) | ✅ lowercase, no indentation, `main:` / `ag:` / `end main`, `31h`/`20h`, no comments; TASM/TLINK OK |
| Generated program logic | ❌ while only `gemini-flash-lite-latest` had free quota, the "1 to 9" program printed `1 ! ! ! …` (DL overwritten). ASKAI reported `Run check: output NOT confirmed - test it` (no false OK). Re‑test after the daily quota reset (08:00 UTC). |
| English, Arabizi and real Arabic questions | ✅ |
| Original TASM files | ✅ unchanged |

## Complete long answers (server 1.0.2, 2026‑11‑17)

* Output limit raised (Gemini counts its "thinking" in it). Answers that stop early, or programs
  without `END`, are continued automatically and joined safely. Generic overlap removal was
  rejected after a test showed it deleted real (repetitive) assembly lines. Answers that are
  still incomplete are labelled as a WARNING, never shown as finished. 9 unit tests.
* Code lines are kept ≤ 76 characters (long `db` messages split), so the DOS screen equals the file.
* TASM "Relative jump out of range" (long programs) is fixed automatically by inserting `jumps`
  after `.model small` and re‑checking with the real TASM, with no AI call. Unit‑tested and
  verified on the program TASM had refused.
* Live (cloud server, DOSBox): 202‑line and 189‑line programs were shown in full. Screen output
  was **identical** to the saved file line by line, from `dosseg` to `end main`; TASM/TLINK OK.
