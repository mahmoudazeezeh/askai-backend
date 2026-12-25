ASKAI - 8086 Assembly AI Assistant  -  Installation (about 2 minutes)
=====================================================================

Requirements: Windows 10 or 11, DOSBox, and a folder with TASM.EXE + TLINK.EXE.
You do NOT need Python, an API key, or to build anything.

1. Copy this folder to the computer (keep client_defaults.json next to the exe).
2. Double-click ASKAI-Setup.exe
   (Windows SmartScreen may warn about an unsigned program:
    click "More info" -> "Run anyway".)
3. The wizard detects your TASM folder (C:\TASM, D:\TASM, C:\DOS\TASM, folders
   mounted in DOSBox, ...). If it is not found, click Browse... and select it.
4. Click Install. Setup will:
   - check TASM.EXE and TLINK.EXE (nothing in your TASM folder is modified;
     only ASKAI.EXE, TASM1.EXE and an ASKAI\ sub-folder are added),
   - register this computer with the ASKAI server (own identity),
   - start the ASKAI bridge now and at every Windows logon,
   - make DOSBox start on drive E: = your TASM folder (adds mount e,
     e: and set path to the DOSBox autoexec; a backup is kept),
   - create Start-menu / desktop shortcuts.
5. Open DOSBox. It is already on E:\ (your TASM folder). Type:
       tasm1

Commands after tasm1 (prompt "> ", no menu):
   asksolve                  type the exercise, an empty line sends it
   askdraw                   describe a drawing, one shape per line:
                               pixel X,Y COLOR      hline Y X1..X2 COLOR
                               vline X Y1..Y2 COLOR line X1,Y1 X2,Y2 COLOR
                               rect X1,Y1 X2,Y2 COLOR [fill]
                               circle CX,CY R COLOR axes COLOR
                               plot y=EXPR x=A..B COLOR
                               move COLOR trail|notrail
                             screen 640x480, (0,0) top-left, centre 320,240
   depask FILE.ASM [notes]   corrected copy of your program
   exit  or  ESC             clears the screen and returns to DOS

One command and back:  tasm1 depask lab3.asm
Old menu (all options):  ASKAI

The free server may sleep when unused: the first question can take about a
minute to wake it up.

Problems?  Start menu -> ASKAI Manager -> Troubleshoot -> Run diagnostics.
