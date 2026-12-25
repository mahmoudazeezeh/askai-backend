@echo off
rem Run the ASKAI backend on THIS computer (development / single-PC use).
rem Secrets file (outside the project): %LOCALAPPDATA%\ASKAI-Backend\backend.env
cd /d "%~dp0.."
set "ASKAI_ENV_FILE=%LOCALAPPDATA%\ASKAI-Backend\backend.env"
if not exist "%ASKAI_ENV_FILE%" (
  echo Missing %ASKAI_ENV_FILE%
  echo Copy config\backend.example.env there and fill in your provider key + admin token.
  exit /b 1
)
py -m backend.main
