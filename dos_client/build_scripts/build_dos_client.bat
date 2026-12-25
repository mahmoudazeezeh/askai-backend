@echo off
rem ==================================================================
rem  Build ASKAI.EXE (16-bit DOS) with YOUR TASM + TLINK inside DOSBox.
rem  Usage:  build_dos_client.bat [TASM_DIR] [DOSBOX_EXE]
rem  Builds in dos_client\build (never inside the TASM folder).
rem ==================================================================
setlocal
set "HERE=%~dp0"
set "ROOT=%HERE%.."
set "TASMDIR=%~1"
set "DOSBOX=%~2"
if "%TASMDIR%"=="" for %%D in (C:\TASM D:\TASM C:\DOS\TASM) do if exist "%%D\TASM.EXE" if "%TASMDIR%"=="" set "TASMDIR=%%D"
if "%DOSBOX%"=="" for %%P in ("%ProgramFiles(x86)%" "%ProgramFiles%") do for /d %%D in ("%%~P\DOSBox*") do if exist "%%D\DOSBox.exe" set "DOSBOX=%%D\DOSBox.exe"
if not exist "%TASMDIR%\TASM.EXE" ( echo TASM.EXE not found. Usage: %~nx0 C:\TASM & exit /b 1 )
if not exist "%DOSBOX%" ( echo DOSBox.exe not found. Usage: %~nx0 C:\TASM "C:\path\DOSBox.exe" & exit /b 1 )

if not exist "%ROOT%\build" mkdir "%ROOT%\build"
del /q "%ROOT%\build\*.*" >nul 2>&1
copy /y "%ROOT%\source\ASKAI.ASM" "%ROOT%\build\ASKAI.ASM" >nul
set SDL_VIDEODRIVER=dummy
"%DOSBOX%" -noconsole -conf "%HERE%build.conf" -c "mount t \"%TASMDIR%\"" -c "mount b \"%ROOT%\build\"" -c "b:" -c "t:\tasm /m2 /z askai.asm > tasm.log" -c "t:\tlink askai.obj > tlink.log" -c "exit"
type "%ROOT%\build\TASM.LOG"
type "%ROOT%\build\TLINK.LOG"
if not exist "%ROOT%\build\ASKAI.EXE" ( echo BUILD FAILED & exit /b 1 )
copy /y "%ROOT%\build\ASKAI.EXE" "%ROOT%\ASKAI.EXE" >nul
echo.
echo Built %ROOT%\ASKAI.EXE
endlocal
