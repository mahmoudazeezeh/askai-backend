@echo off
rem ASKAI backend administration, e.g.:  admin.bat create-enroll-code "Lab 1" --uses 40 --days 60
cd /d "%~dp0.."
set "ASKAI_ENV_FILE=%LOCALAPPDATA%\ASKAI-Backend\backend.env"
py -m backend.admin %*
