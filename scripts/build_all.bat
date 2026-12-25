@echo off
rem 1) build ASKAI.EXE with TASM in DOSBox   2) build dist\ASKAI-Package (ASKAI-Setup.exe)
rem Usage: build_all.bat C:\TASM https://askai.your-domain.com ENR-xxxxxxxx
cd /d "%~dp0.."
call dos_client\build_scripts\build_dos_client.bat %1 || exit /b 1
py -m pip install --quiet pyinstaller
if "%~2"=="" ( py scripts\build_package.py ) else ( py scripts\build_package.py --backend-url %2 --enroll-code %3 )
