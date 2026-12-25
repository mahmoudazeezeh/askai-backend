# Troubleshooting

First step every time: **Start menu → ASKAI Manager → Troubleshoot → Run diagnostics**.
Logs are in `%APPDATA%\ASKAI\` (`bridge.log`, `install.log`, `history.jsonl`).

| Symptom (in DOSBox) | Cause | Fix |
|---|---|---|
| `Illegal command: ASKAI` | DOSBox drive is not your TASM folder, or you are in a sub‑folder | `mount e c:\tasm`, then `e:`; in sub‑folders type `\ASKAI`; check `C:\TASM\ASKAI.EXE` exists (re‑run setup) |
| `ERROR: cannot create request file in E:\ASKAI\` | the `ASKAI\` folder is missing or read‑only | re‑run setup; don't mount the drive read‑only |
| `the Windows bridge did not answer within 10 seconds` | bridge not running, or it watches another folder | open ASKAI Manager → Status → *Start bridge*; Settings → TASM folder must be the folder you mount in DOSBox |
| `not (or no longer) enrolled` / `disabled by the administrator` | token revoked or never issued | Manager → Setup… → enter a new enrollment code |
| `cannot reach the ASKAI server` | no internet, firewall, or server down | check internet; open `https://<server>/v1/health` in a browser |
| `Secure (HTTPS) connection ... failed` | wrong PC clock or bad certificate | fix the date/time; check the URL |
| `free quota / credits are exhausted` | provider quota used up (server side) | admin: wait for the reset, add another provider key, or `set-chain` |
| `Daily limit reached` | per‑computer limit | wait until tomorrow (UTC), or admin `set-limits` |
| `no response after 300 seconds` | provider extremely slow | try again; shorter questions |
| answer says `[Arabic text - read it in the ASKAI Manager window]` | DOSBox can't display Arabic script | read it in Manager → Recent requests, or ask in English / Arabizi |
| strange `?` characters | non‑ASCII characters (the DOS screen is ASCII only) | expected; the full text is in the Manager |
| `RESP.TXT` missing / stale | antivirus locking the files or OneDrive syncing the TASM folder | exclude the TASM folder from sync / real‑time scanning |
| DOSBox shows old file list after ASKAI saved `FILE_F.ASM` | DOSBox directory cache | type `rescan` (DOSBox internal command) |

**Arabic encoding notes**: DOSBox 0.74 uses code page 437 and has no Arabic keyboard
layout, so ASKAI's DOS screen is English‑only by design. The bridge converts answers to
ASCII (smart quotes → `"`, arrows → `->` and so on). The Windows Manager uses full Unicode.
