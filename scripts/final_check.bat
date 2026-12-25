@echo off
rem Run after restarting Windows: checks ASKAI end-to-end in your real DOSBox + TASM.
rem A DOSBox window opens and closes by itself a few times - that is normal.
cd /d "%~dp0.."
py scripts\final_check.py %*
echo.
pause
