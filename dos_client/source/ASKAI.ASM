; =====================================================================
;  ASKAI.ASM  -  ASKAI 8086 Assembly AI Assistant  (DOS client)
;
;  16-bit real-mode DOS program, built with TASM + TLINK.
;  Talks to the Windows bridge (bridge\main.py) through files in
;  <dir of ASKAI.EXE>\ASKAI\  :
;
;     REQ.TMP  -> written by this client, then renamed to REQ.TXT
;     REQ.TXT  -> picked up (and deleted) by the Windows bridge
;     RESP.TXT -> written atomically by the bridge, read by this client
;
;  The client never writes to any .ASM file of the user. It only
;  opens user files read-only to check that they exist.
;
;  Usage:  ASKAI                       direct code request (menu hidden)
;          ASKAI MENU                  interactive menu (or file ASKAI\MENU.ON)
;          ASKAI HELP                  help
;          ASKAI EXPLAIN FILE.ASM      explain a file
;          ASKAI DEBUG FILE.ASM [ERR]  debug a file (+ optional TASM log)
;          ASKAI SOLVE text            solve an exercise
;          ASKAI TRACE FILE.ASM|code   trace instructions
;          ASKAI REGS  FILE.ASM|code   registers and FLAGS
;          ASKAI GENERATE text         generate code
;          ASKAI HISTORY               conversation history
;          ASKAI any other question    ask a question
;          ASKAI /P ...                force paging (even if redirected)
;          ASKAI SHELL                 command mode (same as TASM1)
;
;  Command mode - the same program copied as TASM1.EXE (or ASKAI SHELL):
;          TASM1                       prompt '> ', no menu. Commands:
;            asksolve [text]           solve a lab question (several lines,
;                                      an EMPTY line sends it)
;            askdraw [text]            describe a drawing, get the program
;            depask FILE.ASM [notes]   corrected copy of a program
;            exit                      back to DOS (ESC works everywhere);
;                                      the screen is cleared on the way out
;          TASM1 asksolve text ...     one command, then back to DOS
; =====================================================================

        DOSSEG
        .MODEL SMALL
        .STACK 800h
        LOCALS @@
        JUMPS

CR        EQU 13
LF        EQU 10
ESCKEY    EQU 27
MAXTEXT   EQU 6000              ; max request text bytes
PAGELINES EQU 22                ; lines per screen page
PICKUP_T  EQU 182               ; 10 s  : bridge must pick up request
TOTAL_T   EQU 10920             ; 600 s : overall response timeout

PRINT   MACRO msg
        push si
        mov  si, OFFSET msg
        call PutZ
        pop  si
        ENDM

        .DATA
; ---------------------------------------------------------------- state
PspSeg     dw 0
IsConsole  db 0
DoPage     db 0
LineCnt    dw 0
ReqCount   dw 0
StartTick  dw 0
Elapsed    dw 0
LastSec    dw 0
Picked     db 0
OutHandle  dw 0
FHandle    dw 0
FPos       dw 0
FLen       dw 0
ModePtr    dw 0
TextLen    dw 0
ExitCode   db 0
Quiet      db 0                 ; 1 = direct mode: no titles, prompts, status
ForceMenu  db 0                 ; 1 = "ASKAI MENU" typed
ShellMode  db 0                 ; 1 = command mode (TASM1.EXE / ASKAI SHELL)
OneShot    db 0                 ; 1 = command given after TASM1, run it once
EscQuit    db 0                 ; 1 = ESC pressed: leave command mode
LkStart    dw 0                 ; GetLineK: buffer start
LkMax      dw 0                 ;           max chars
LkLen      dw 0                 ;           chars typed

SessId     db '00000000',0
ReqId      db '00000000',0

CmdTail    db 130 dup(0)
FileName   db 80 dup(0)
LogName    db 80 dup(0)
CwdBuf     db 'C:\', 70 dup(0)
CommDir    db 100 dup(0)
PReqTmp    db 128 dup(0)
PReqTxt    db 128 dup(0)
PMenuOn    db 128 dup(0)
CmdLine    db 130 dup(0)
PResp      db 128 dup(0)
LineBuf    db 132 dup(0)
InBuf      db 118, 0, 120 dup(0)
TextBuf    db MAXTEXT+140 dup(0)
FBuf       db 512 dup(0)

; ---------------------------------------------------------------- names
sAskaiDir  db 'ASKAI\',0
sReqTmp    db 'REQ.TMP',0
sReqTxt    db 'REQ.TXT',0
sResp      db 'RESP.TXT',0

mdAsk       db 'ASK',0
mSolve     db 'SOLVE',0
mExplain   db 'EXPLAIN',0
mDebug     db 'DEBUG',0
mTrace     db 'TRACE',0
mRegs      db 'REGS',0
mGenerate  db 'GENERATE',0
mHistory   db 'HISTORY',0

; command-line keywords (word, mode, kind: 0=text 1=file 2=file-or-text)
wHelp      db 'HELP',0
wMenu      db 'MENU',0
sMenuOn    db 'MENU.ON',0
wAsk       db 'ASK',0
wSolve     db 'SOLVE',0
wExplain   db 'EXPLAIN',0
wDebug     db 'DEBUG',0
wTrace     db 'TRACE',0
wRegs      db 'REGS',0
wFlags     db 'FLAGS',0
wGenerate  db 'GENERATE',0
wHistory   db 'HISTORY',0
wShell     db 'SHELL',0
wAskSolve  db 'ASKSOLVE',0
wAskDraw   db 'ASKDRAW',0
wDepask    db 'DEPASK',0
wExit      db 'EXIT',0
sExe1      db 'TASM1.',0
sExe2      db 'ASKAI1.',0
sDrawMark  db '#DRAW',CR,LF,0
sFixMark   db '#FIX',CR,LF,'Fix the bugs in ',0
sShPrompt  db '> ',0
sUnknown   db '?',CR,LF,0
KwTable    dw OFFSET wAsk,      OFFSET mdAsk,      0
           dw OFFSET wSolve,    OFFSET mSolve,    0
           dw OFFSET wExplain,  OFFSET mExplain,  1
           dw OFFSET wDebug,    OFFSET mDebug,    1
           dw OFFSET wTrace,    OFFSET mTrace,    2
           dw OFFSET wRegs,     OFFSET mRegs,     2
           dw OFFSET wFlags,    OFFSET mRegs,     2
           dw OFFSET wGenerate, OFFSET mGenerate, 0
           dw OFFSET wHistory,  OFFSET mHistory,  3
           dw 0

; --------------------------------------------------------- request header
hMagic     db 'ASKAI/1',CR,LF,'ID=',0
hSess      db CR,LF,'SESSION=',0
hExe       db CR,LF,'EXEDIR=',0
hMode      db CR,LF,'MODE=',0
hCwd       db CR,LF,'CWD=',0
hFile      db CR,LF,'FILE=',0
hLog       db CR,LF,'LOG=',0
hSep       db CR,LF,'---',CR,LF,0
sIdEq      db 'ID=',0
sDashes    db '---',0

; ---------------------------------------------------------------- texts
sCRLF      db CR,LF,0
sBanner    db '========================================',CR,LF
           db '          ASKAI - 8086 ASSISTANT',CR,LF
           db '========================================',CR,LF,0
sMenu      db '1. Ask an Assembly Question',CR,LF
           db '2. Solve a Programming Exercise',CR,LF
           db '3. Explain ASM File',CR,LF
           db '4. Debug ASM File',CR,LF
           db '5. Trace Instructions',CR,LF
           db '6. Calculate Registers and FLAGS',CR,LF
           db '7. Generate Assembly Code',CR,LF
           db '8. Conversation History',CR,LF
           db '9. Exit',CR,LF
           db CR,LF
           db '   N = new conversation   H = help',CR,LF
           db CR,LF
           db 'Select: ',0

sT1        db CR,LF,'--- 1. Ask an Assembly Question ---',CR,LF,0
sT2        db CR,LF,'--- 2. Solve a Programming Exercise ---',CR,LF,0
sT3        db CR,LF,'--- 3. Explain ASM File ---',CR,LF,0
sT4        db CR,LF,'--- 4. Debug ASM File ---',CR,LF,0
sT5        db CR,LF,'--- 5. Trace Instructions ---',CR,LF,0
sT6        db CR,LF,'--- 6. Calculate Registers and FLAGS ---',CR,LF,0
sT7        db CR,LF,'--- 7. Generate Assembly Code ---',CR,LF,0

sMulti     db 'Type your text (several lines allowed, English or Arabizi).',CR,LF
           db 'Finish with an EMPTY line. Empty first line = back to menu.',CR,LF,0
sMultiCode db 'Type the instructions (one per line). Add initial values',CR,LF
           db 'if known, e.g.  AX=1234H  BX=0010H  CF=0',CR,LF
           db 'Finish with an EMPTY line. Empty first line = back to menu.',CR,LF,0
sPrompt    db '> ',0
sAskFile   db 'ASM file name (e.g. FILE.ASM, Enter = back): ',0
sAskFOrC   db 'ASM file name, or just Enter to type the code: ',0
sAskQ      db 'Specific question about it (Enter = skip): ',0
sAskErr    db 'TASM error log file, Enter = skip',CR,LF
           db '  (create one with:  TASM FILE.ASM > ERR.TXT) : ',0
sNotFound  db 'File not found: ',0
sTooLong   db '[text limit reached - remaining lines ignored]',CR,LF,0
sNewConv   db CR,LF,'New conversation started (history cleared).',CR,LF,0

sWait1     db CR,'Waiting for AI... ',0
sWait2     db 's   (ESC = cancel)   ',0
sEraseLn   db CR,'                                                  ',CR,0
sMore      db '-- More --  (any key = next page, ESC = stop)',0
sMoreErase db CR,'                                              ',CR,0
sAnyKey    db CR,LF,'[Saved as ASKAI\LAST.TXT]  Press any key for menu...',0

eCreate    db CR,LF,'ERROR: cannot create request file in ',0
eCreate2   db CR,LF,'Run scripts\install.bat on Windows to create it.',CR,LF,0
eNoBridge  db CR,LF,'ERROR: the Windows bridge did not answer within 10 seconds.',CR,LF
           db 'Start "ASKAI Manager" on Windows (desktop / Start menu),',CR,LF
           db 'then try again.',CR,LF,0
eTimeout   db CR,LF,'ERROR: no response after 600 seconds (timeout).',CR,LF,0
eCancel    db CR,LF,'Request cancelled.',CR,LF,0

sHelp      db 'ASKAI - 8086 Assembly AI Assistant (DOS client)',CR,LF
           db CR,LF
           db '  ASKAI                       type a code request, empty line sends',CR,LF
           db '  ASKAI MENU                  full menu (or create ASKAI\MENU.ON)',CR,LF
           db '  ASKAI question ...          ask a question directly',CR,LF
           db '  ASKAI SOLVE exercise ...    solve an exercise',CR,LF
           db '  ASKAI EXPLAIN FILE.ASM      explain a source file',CR,LF
           db '  ASKAI DEBUG FILE.ASM [ERR]  debug a file (+ TASM error log)',CR,LF
           db '  ASKAI TRACE FILE.ASM        trace instructions step by step',CR,LF
           db '  ASKAI REGS MOV AX,5 ...     registers and FLAGS',CR,LF
           db '  ASKAI GENERATE task ...     generate TASM code',CR,LF
           db '  ASKAI HISTORY               this session',39,'s questions',CR,LF
           db '  ASKAI /P ...                force page pauses',CR,LF
           db '  TASM1                       command mode: asksolve, askdraw,',CR,LF
           db '                              depask FILE.ASM, exit (or ESC)',CR,LF
           db CR,LF
           db 'The ASKAI Manager must be running on Windows (tray/startup).',CR,LF
           db 'Your .ASM files are only read, never modified. Corrected code',CR,LF
           db 'is saved next to it as NAME_F.ASM, generated code as FILE.ASM, FILE1.ASM...',CR,LF
           db 'DOS screens show ASCII only: ask in English or in Arabic',CR,LF
           db 'written with Latin letters (e.g. "shou ya3ni MOV?").',CR,LF
           db 'For real Arabic script use the ASKAI Manager window on Windows.',CR,LF,0

        .CODE
; =====================================================================
;  Entry point
; =====================================================================
MAIN PROC
        mov  ax, @DATA
        mov  ds, ax
        mov  PspSeg, es
        cld

        ; copy command tail (PSP:80h) into CmdTail
        mov  cl, es:[80h]
        xor  ch, ch
        mov  si, 81h
        mov  di, OFFSET CmdTail
        cmp  cx, 126
        jbe  @@tail
        mov  cx, 126
@@tail: jcxz @@tdone
        mov  al, es:[si]
        cmp  al, CR
        je   @@tdone
        mov  [di], al
        inc  si
        inc  di
        dec  cx
        jmp  @@tail
@@tdone:
        mov  byte ptr [di], 0
        mov  ax, ds
        mov  es, ax

        call InitCommDir           ; ShellMode=1 if run as TASM1.EXE
        call NewSession
        call CheckConsole
        cmp  ShellMode, 0
        je   @@args
        call ShellMain             ; command tail = one command, if any
        jmp  @@exit
@@args: call ParseCmdLine          ; CF=1 -> command line was handled
        jc   @@exit
        cmp  ShellMode, 0          ; "ASKAI SHELL"
        je   @@nosh
        mov  CmdTail, 0
        call ShellMain
        jmp  @@exit
@@nosh:

        ; Plain "ASKAI": the menu is hidden for now - go straight to
        ; code generation (option 7). "ASKAI MENU", or a file ASKAI\MENU.ON,
        ; brings the full menu back (menu code is unchanged).
        cmp  ForceMenu, 0
        jne  @@menu
        mov  si, OFFSET PMenuOn
        call FileExists
        jnc  @@menu
        call DirectGenerate
        jmp  @@exit
@@menu: call MenuLoop
@@exit:
        mov  al, ExitCode
        mov  ah, 4Ch
        int  21h
MAIN ENDP

; =====================================================================
;  Interactive menu
; =====================================================================
MenuLoop PROC
@@menu:
        call ClrScr
        PRINT sBanner
        PRINT sMenu
@@key:  call GetKey
        call UpCase
        cmp  al, '1'
        je   @@o1
        cmp  al, '2'
        je   @@o2
        cmp  al, '3'
        je   @@o3
        cmp  al, '4'
        je   @@o4
        cmp  al, '5'
        je   @@o5
        cmp  al, '6'
        je   @@o6
        cmp  al, '7'
        je   @@o7
        cmp  al, '8'
        je   @@o8
        cmp  al, '9'
        je   @@quit
        cmp  al, ESCKEY
        je   @@quit
        cmp  al, 'N'
        je   @@new
        cmp  al, 'H'
        je   @@help
        cmp  al, 1Ah               ; ^Z / end of redirected input
        je   @@quit
        jmp  @@key

@@o1:   mov  si, OFFSET sT1
        mov  bx, OFFSET mdAsk
        call DoTextMode
        jmp  @@menu
@@o2:   mov  si, OFFSET sT2
        mov  bx, OFFSET mSolve
        call DoTextMode
        jmp  @@menu
@@o3:   call DoExplain
        jmp  @@menu
@@o4:   call DoDebug
        jmp  @@menu
@@o5:   mov  si, OFFSET sT5
        mov  bx, OFFSET mTrace
        call DoCodeMode
        jmp  @@menu
@@o6:   mov  si, OFFSET sT6
        mov  bx, OFFSET mRegs
        call DoCodeMode
        jmp  @@menu
@@o7:   mov  si, OFFSET sT7
        mov  bx, OFFSET mGenerate
        call DoTextMode
        jmp  @@menu
@@o8:   call ClearRequest
        mov  ModePtr, OFFSET mHistory
        call Transact
        call PressKey
        jmp  @@menu
@@new:  call NewSession
        PRINT sNewConv
        call PressKey
        jmp  @@menu
@@help: call ClrScr
        PRINT sHelp
        call PressKey
        jmp  @@menu
@@quit: call ClrAll                ; leave a clean, normal DOS screen
        ret
MenuLoop ENDP

; ---------------------------------------------------------------------
ClearRequest PROC                  ; reset file/log/text fields
        mov  FileName, 0
        mov  LogName, 0
        mov  TextLen, 0
        mov  TextBuf, 0
        ret
ClearRequest ENDP

; DoTextMode: SI = title, BX = mode.  Multi-line text request.
DoTextMode PROC
        push bx
        call ClearRequest
        call PutZ
        PRINT sMulti
        call ReadMulti
        pop  bx
        cmp  TextLen, 0
        je   @@back
        mov  ModePtr, bx
        call Transact
        call PressKey
@@back: ret
DoTextMode ENDP

; DoCodeMode: SI = title, BX = mode.  File name or typed code.
DoCodeMode PROC
        push bx
        call ClearRequest
        call PutZ
        PRINT sAskFOrC
        call ReadLine
        jcxz @@typed
        mov  di, OFFSET FileName
        mov  cx, 79
        call CopyToken
        mov  si, OFFSET FileName
        call FileExists
        jc   @@miss
        PRINT sAskQ
        call ReadLineToText
        jmp  @@send
@@typed:
        PRINT sMultiCode
        call ReadMulti
        cmp  TextLen, 0
        je   @@cancel
@@send: pop  bx
        mov  ModePtr, bx
        call Transact
        call PressKey
        ret
@@miss: call ReportMissing
@@cancel:
        pop  bx
        ret
DoCodeMode ENDP

DoExplain PROC
        call ClearRequest
        PRINT sT3
        call AskFileName
        jc   @@back
        PRINT sAskQ
        call ReadLineToText
        mov  ModePtr, OFFSET mExplain
        call Transact
        call PressKey
@@back: ret
DoExplain ENDP

DoDebug PROC
        call ClearRequest
        PRINT sT4
        call AskFileName
        jc   @@back
        PRINT sAskErr
        call AskLogName
        jc   @@back
        PRINT sAskQ
        call ReadLineToText
        mov  ModePtr, OFFSET mDebug
        call Transact
        call PressKey
@@back: ret
DoDebug ENDP

; ---------------------------------------------------------------------
; AskFileName: prompt for a source file, verify it exists.
;   CF=1 -> cancelled / not found (message shown)
AskFileName PROC
        PRINT sAskFile
        call ReadLine
        jcxz @@cancel
        mov  di, OFFSET FileName
        mov  cx, 79
        call CopyToken
        mov  si, OFFSET FileName
        call FileExists
        jc   @@missing
        clc
        ret
@@missing:
        call ReportMissing
@@cancel:
        stc
        ret
AskFileName ENDP

; AskLogName: optional log file. Empty -> ok (no log). CF=1 on missing.
AskLogName PROC
        call ReadLine
        jcxz @@none
        mov  di, OFFSET LogName
        mov  cx, 79
        call CopyToken
        mov  si, OFFSET LogName
        call FileExists
        jc   @@missing
@@none: clc
        ret
@@missing:
        call ReportMissing
        stc
        ret
AskLogName ENDP

ReportMissing PROC                 ; SI = name
        PRINT sNotFound
        call PutZ
        PRINT sCRLF
        call PressKey
        ret
ReportMissing ENDP

; FileExists: SI = file name. CF=1 if it cannot be opened (read-only).
FileExists PROC
        push ax
        push bx
        push dx
        mov  dx, si
        mov  ax, 3D00h             ; open, read-only
        int  21h
        jc   @@no
        mov  bx, ax
        mov  ah, 3Eh
        int  21h
        clc
@@no:   pop  dx
        pop  bx
        pop  ax
        ret
FileExists ENDP

; ---------------------------------------------------------------------
; ReadMulti: read lines into TextBuf until an empty line.
ReadMulti PROC
@@line: cmp  Quiet, 0
        jne  @@nopr
        PRINT sPrompt
@@nopr: call ReadLine              ; SI = text, CX = len
        jcxz @@done
        mov  ax, TextLen
        add  ax, cx
        add  ax, 2
        cmp  ax, MAXTEXT
        ja   @@full
        mov  di, OFFSET TextBuf
        add  di, TextLen
        rep  movsb
        mov  al, CR
        stosb
        mov  al, LF
        stosb
        mov  byte ptr [di], 0
        sub  di, OFFSET TextBuf
        mov  TextLen, di
        jmp  @@line
@@full: PRINT sTooLong
@@done: ret
ReadMulti ENDP

; ReadLineToText: one line into TextBuf (may be empty)
ReadLineToText PROC
        call ReadLine
        mov  di, OFFSET TextBuf
        mov  TextLen, cx
        rep  movsb
        mov  byte ptr [di], 0
        ret
ReadLineToText ENDP

; =====================================================================
;  Command line mode
; =====================================================================
; ParseCmdLine: CF=0 -> no arguments (go interactive)
;               CF=1 -> handled (program should exit)
ParseCmdLine PROC
        call ClearRequest
        mov  si, OFFSET CmdTail
@@again:
        call SkipSpaces
        cmp  byte ptr [si], 0
        jne  @@have
        clc                        ; nothing (left) -> interactive
        ret
@@have: cmp  byte ptr [si], '/'
        jne  @@word
        mov  al, [si+1]
        call UpCase
        cmp  al, 'P'
        je   @@slp
        cmp  al, '?'
        je   @@help
        cmp  al, 'H'
        je   @@help
        jmp  @@askall              ; unknown switch: treat as question
@@slp:  add  si, 2
        mov  DoPage, 1
        jmp  @@again

        ; ---- keyword?
@@word: mov  di, OFFSET wHelp
        call MatchWord
        jnc  @@help
        mov  di, OFFSET wShell     ; "ASKAI SHELL" -> command mode
        call MatchWord
        jc   @@notshell
        mov  ShellMode, 1
        clc
        ret
@@notshell:
        mov  di, OFFSET wMenu      ; "ASKAI MENU" -> full menu
        call MatchWord
        jc   @@notmenu
        mov  ForceMenu, 1
        clc
        ret
@@notmenu:
        mov  bx, OFFSET KwTable
@@kw:   mov  di, [bx]
        or   di, di
        jz   @@askall
        call MatchWord
        jnc  @@found
        add  bx, 6
        jmp  @@kw
@@found:
        mov  ax, [bx+2]
        mov  ModePtr, ax
        mov  ax, [bx+4]
        call SkipSpaces
        cmp  ax, 3
        je   @@send                ; HISTORY: no arguments
        cmp  ax, 0
        je   @@rest
        ; ---- kind 1/2: first token may be a file
        cmp  byte ptr [si], 0
        je   @@help
        push ax
        push si
        mov  di, OFFSET FileName
        mov  cx, 79
        call CopyToken
        mov  dx, si                ; DX = position after token
        mov  si, OFFSET FileName
        call FileExists
        pop  si
        pop  ax
        jnc  @@isfile
        cmp  ax, 2
        je   @@astext              ; TRACE/REGS: no file -> typed code
        jmp  @@miss
@@astext:
        mov  FileName, 0
        jmp  @@rest
@@isfile:
        mov  si, dx
        call SkipSpaces
        cmp  byte ptr [si], 0
        je   @@send
        cmp  ModePtr, OFFSET mDebug
        jne  @@rest                ; rest = extra question
        mov  di, OFFSET LogName    ; DEBUG FILE.ASM ERR.TXT
        mov  cx, 79
        call CopyToken
        push si
        mov  si, OFFSET LogName
        call FileExists
        pop  si
        jc   @@miss2
        call SkipSpaces
        jmp  @@rest

@@askall:
        mov  ModePtr, OFFSET mdAsk
@@rest: mov  di, OFFSET TextBuf
        xor  cx, cx
@@rl:   lodsb
        or   al, al
        jz   @@rd
        cmp  cx, 126
        jae  @@rl
        stosb
        inc  cx
        jmp  @@rl
@@rd:   mov  byte ptr [di], 0
        mov  TextLen, cx
        cmp  FileName, 0
        jne  @@send
        jcxz @@help

@@send: call Transact
        stc
        ret

@@help: PRINT sHelp
        stc
        ret

@@miss2:
        mov  si, OFFSET LogName
        jmp  @@missp
@@miss: mov  si, OFFSET FileName
@@missp:
        PRINT sNotFound
        call PutZ
        PRINT sCRLF
        mov  ExitCode, 2
        stc
        ret
ParseCmdLine ENDP

; MatchWord: CF=0 if the word at SI equals keyword DI (followed by
;            blank or end). On match SI is advanced past the word.
MatchWord PROC
        push si
        push di
@@l:    mov  al, [di]
        or   al, al
        jz   @@end
        mov  ah, al
        mov  al, [si]
        call UpCase
        cmp  al, ah
        jne  @@no
        inc  si
        inc  di
        jmp  @@l
@@end:  mov  al, [si]
        cmp  al, ' '
        ja   @@no
        pop  di
        add  sp, 2                 ; drop saved SI (keep advanced SI)
        clc
        ret
@@no:   pop  di
        pop  si
        stc
        ret
MatchWord ENDP

; =====================================================================
;  Request / response transaction
; =====================================================================
; Transact: send request (ModePtr, FileName, LogName, TextBuf) and show
;           the answer. Sets ExitCode on failure.
Transact PROC
        call SendRequest
        jc   @@fail
        call WaitResponse
        jc   @@fail
        call ShowResponse
        ret
@@fail: mov  ExitCode, 1
        ret
Transact ENDP

; SendRequest: write REQ.TMP and rename it to REQ.TXT.  CF=1 on error.
SendRequest PROC
        ; ---- new request id = ticks(low word) + counter
        inc  ReqCount
        call GetTicks
        mov  di, OFFSET ReqId
        call HexWord
        mov  ax, ReqCount
        call HexWord
        mov  byte ptr [di], 0

        call GetCwd

        ; ---- remove leftovers of earlier requests
        mov  dx, OFFSET PResp
        call DeleteFile
        mov  dx, OFFSET PReqTxt
        call DeleteFile
        mov  dx, OFFSET PReqTmp
        call DeleteFile

        ; ---- create REQ.TMP
        mov  dx, OFFSET PReqTmp
        xor  cx, cx
        mov  ah, 3Ch
        int  21h
        jnc  @@ok
        PRINT eCreate
        PRINT CommDir
        PRINT eCreate2
        stc
        ret
@@ok:   mov  OutHandle, ax

        mov  si, OFFSET hMagic
        call FWriteZ
        mov  si, OFFSET ReqId
        call FWriteZ
        mov  si, OFFSET hSess
        call FWriteZ
        mov  si, OFFSET SessId
        call FWriteZ
        mov  si, OFFSET hExe
        call FWriteZ
        mov  si, OFFSET CommDir
        call FWriteZ
        mov  si, OFFSET hMode
        call FWriteZ
        mov  si, ModePtr
        call FWriteZ
        mov  si, OFFSET hCwd
        call FWriteZ
        mov  si, OFFSET CwdBuf
        call FWriteZ
        mov  si, OFFSET hFile
        call FWriteZ
        mov  si, OFFSET FileName
        call FWriteZ
        mov  si, OFFSET hLog
        call FWriteZ
        mov  si, OFFSET LogName
        call FWriteZ
        mov  si, OFFSET hSep
        call FWriteZ
        mov  cx, TextLen
        jcxz @@notext
        mov  dx, OFFSET TextBuf
        mov  bx, OutHandle
        mov  ah, 40h
        int  21h
@@notext:
        mov  bx, OutHandle
        mov  ah, 3Eh
        int  21h

        ; ---- publish: REQ.TMP -> REQ.TXT
        mov  dx, OFFSET PReqTmp
        mov  di, OFFSET PReqTxt
        mov  ah, 56h
        int  21h
        jnc  @@done
        mov  dx, OFFSET PReqTxt
        call DeleteFile
        mov  dx, OFFSET PReqTmp
        mov  di, OFFSET PReqTxt
        mov  ah, 56h
        int  21h
        jnc  @@done
        PRINT eCreate
        PRINT CommDir
        PRINT eCreate2
        stc
        ret
@@done: clc
        ret
SendRequest ENDP

; WaitResponse: wait until RESP.TXT with our ID appears.
;   CF=0 -> FHandle open, positioned after the ID line.
WaitResponse PROC
        call GetTicks
        mov  StartTick, ax
        mov  Picked, 0
        mov  LastSec, 0FFFFh
        PRINT sCRLF
@@loop:
        call GetTicks
        sub  ax, StartTick
        mov  Elapsed, ax
        ; ---- status line once per second (console only, not in direct mode)
        cmp  IsConsole, 0
        je   @@nostat
        cmp  Quiet, 0
        jne  @@nostat
        xor  dx, dx
        mov  bx, 18
        div  bx
        cmp  ax, LastSec
        je   @@nostat
        mov  LastSec, ax
        PRINT sWait1
        call PrintNum
        PRINT sWait2
@@nostat:
        ; ---- ESC = cancel (BIOS keyboard, not redirected stdin)
        mov  ah, 01h
        int  16h
        jz   @@nokey
        xor  ah, ah
        int  16h
        cmp  al, ESCKEY
        jne  @@nokey
        mov  dx, OFFSET PReqTxt
        call DeleteFile
        call EraseStatus
        mov  EscQuit, 1
        cmp  ShellMode, 0
        jne  @@escq
        PRINT eCancel
@@escq: stc
        ret
@@nokey:
        cmp  Picked, 0
        jne  @@resp
        ; ---- has the bridge taken REQ.TXT yet?
        mov  si, OFFSET PReqTxt
        call FileExists
        jc   @@taken
        cmp  Elapsed, PICKUP_T
        jb   @@sleep
        mov  dx, OFFSET PReqTxt
        call DeleteFile
        call EraseStatus
        PRINT eNoBridge
        stc
        ret
@@taken:
        mov  Picked, 1
@@resp:
        ; ---- is there a response?
        mov  dx, OFFSET PResp
        mov  ax, 3D00h
        int  21h
        jc   @@noresp
        mov  FHandle, ax
        mov  FPos, 0
        mov  FLen, 0
        call ReadLineF             ; first line must be ID=<our id>
        jc   @@wrong
        mov  si, OFFSET LineBuf
        mov  di, OFFSET sIdEq
        call StrPrefix
        jc   @@wrong
        add  si, 3
        mov  di, OFFSET ReqId
        call StrEqual
        jc   @@wrong
        call EraseStatus
        clc
        ret
@@wrong:                           ; stale answer of an older request
        mov  bx, FHandle
        mov  ah, 3Eh
        int  21h
        mov  dx, OFFSET PResp
        call DeleteFile
@@noresp:
        cmp  Elapsed, TOTAL_T
        jb   @@sleep
        call EraseStatus
        PRINT eTimeout
        stc
        ret
@@sleep:
        mov  cx, 4                 ; ~0.2 s
@@h:    sti
        hlt
        loop @@h
        jmp  @@loop
WaitResponse ENDP

EraseStatus PROC
        cmp  IsConsole, 0
        je   @@x
        cmp  Quiet, 0
        jne  @@x
        PRINT sEraseLn
@@x:    ret
EraseStatus ENDP

; ShowResponse: skip header up to '---', print body with paging.
ShowResponse PROC
@@hdr:  call ReadLineF
        jc   @@close
        mov  si, OFFSET LineBuf
        mov  di, OFFSET sDashes
        call StrEqual
        jc   @@hdr
        mov  LineCnt, 0
        call ReadLineF
        jc   @@close
@@body: mov  si, OFFSET LineBuf
        call PutZ
        PRINT sCRLF
        call ReadLineF             ; read ahead: no -- More -- after the
        jc   @@close               ; last line of the answer
        cmp  DoPage, 0
        je   @@body
        inc  LineCnt
        cmp  LineCnt, PAGELINES
        jb   @@body
        mov  LineCnt, 0
        PRINT sMore
        call GetKey
        push ax
        PRINT sMoreErase
        pop  ax
        cmp  al, ESCKEY
        je   @@escp
        cmp  al, 1Ah
        je   @@close
        jmp  @@body
@@escp: mov  EscQuit, 1
@@close:
        mov  bx, FHandle
        mov  ah, 3Eh
        int  21h
        ret
ShowResponse ENDP

; ReadLineF: read one line of FHandle into LineBuf (CR stripped).
;   CF=1 at end of file with nothing read.
ReadLineF PROC
        mov  di, OFFSET LineBuf
        xor  dx, dx                ; DX = chars stored
        xor  bp, bp                ; BP = any byte read?
@@next: call GetC
        jc   @@eof
        inc  bp
        cmp  al, LF
        je   @@end
        cmp  al, CR
        je   @@next
        cmp  al, 1Ah
        je   @@next
        cmp  dx, 128
        jae  @@end2                ; very long line: split it
        mov  [di], al
        inc  di
        inc  dx
        jmp  @@next
@@end2: dec  FPos                  ; push the byte back
@@end:  mov  byte ptr [di], 0
        clc
        ret
@@eof:  mov  byte ptr [di], 0
        or   bp, bp
        jz   @@none
        clc
        ret
@@none: stc
        ret
ReadLineF ENDP

; GetC: next byte of FHandle in AL. CF=1 at EOF.
GetC PROC
        push bx
        mov  bx, FPos
        cmp  bx, FLen
        jb   @@have
        push cx
        push dx
        mov  bx, FHandle
        mov  cx, 512
        mov  dx, OFFSET FBuf
        mov  ah, 3Fh
        int  21h
        pop  dx
        pop  cx
        jc   @@eof
        or   ax, ax
        jz   @@eof
        mov  FLen, ax
        xor  bx, bx
@@have: mov  al, FBuf[bx]
        inc  bx
        mov  FPos, bx
        pop  bx
        clc
        ret
@@eof:  mov  FLen, 0
        mov  FPos, 0
        pop  bx
        stc
        ret
GetC ENDP

; =====================================================================
;  Initialisation helpers
; =====================================================================
; InitCommDir: CommDir = directory of ASKAI.EXE + 'ASKAI\'
InitCommDir PROC
        mov  es, PspSeg
        mov  ax, es:[2Ch]          ; environment segment
        mov  es, ax
        xor  si, si
        mov  di, OFFSET CommDir
        mov  bx, di                ; BX = position after last '\'
@@scan: cmp  si, 7FF0h
        ja   @@fallback
        cmp  word ptr es:[si], 0
        je   @@found
        inc  si
        jmp  @@scan
@@found:
        add  si, 4                 ; skip 00 00 and the string count
        mov  cx, 90
@@cp:   mov  al, es:[si]
        or   al, al
        jz   @@end
        mov  [di], al
        inc  si
        inc  di
        cmp  al, '\'
        jne  @@nx
        mov  bx, di
@@nx:   loop @@cp
@@fallback:
        mov  bx, OFFSET CommDir    ; unknown -> relative to current dir
@@end:  mov  ax, ds
        mov  es, ax
        mov  si, bx                ; file name of this program
        mov  di, OFFSET sExe1      ; TASM1.EXE
        call StrPrefix
        jnc  @@shell
        mov  di, OFFSET sExe2      ; ASKAI1.EXE (older name)
        call StrPrefix
        jc   @@notsh
@@shell:
        mov  ShellMode, 1
@@notsh:
        mov  di, bx
        mov  si, OFFSET sAskaiDir
        call StrCpy

        mov  di, OFFSET PReqTmp
        mov  si, OFFSET sReqTmp
        call MakePath
        mov  di, OFFSET PReqTxt
        mov  si, OFFSET sReqTxt
        call MakePath
        mov  di, OFFSET PResp
        mov  si, OFFSET sResp
        call MakePath
        mov  di, OFFSET PMenuOn
        mov  si, OFFSET sMenuOn
        call MakePath
        ret
InitCommDir ENDP

; DirectGenerate: option 7 without the menu, titles, prompts or status
; line - the screen stays a plain DOS screen. Type the request (several
; lines allowed), an EMPTY line sends it; the code is shown in full and
; the program returns to the DOS prompt. Empty first line = just exit.
DirectGenerate PROC
        mov  Quiet, 1
        call ClearRequest
        call ReadMulti
        cmp  TextLen, 0
        je   @@x
        mov  ModePtr, OFFSET mGenerate
        call Transact
@@x:    ret
DirectGenerate ENDP

; =====================================================================
;  Command mode (TASM1): no menu, a '> ' prompt and four commands
; =====================================================================
; ShellMain: run the command in CmdTail once, or loop on '> '.
;            ESC (at the prompt, while typing, waiting or paging) or
;            "exit" clears the screen and returns to DOS.
ShellMain PROC
        mov  si, OFFSET CmdTail
        call SkipSpaces
        cmp  byte ptr [si], 0
        je   @@loop
        mov  OneShot, 1
        call ShellCmd
        ret
@@loop: mov  EscQuit, 0
        PRINT sShPrompt
        mov  di, OFFSET CmdLine
        mov  cx, 126
        call GetLineK
        jc   @@quit
        call ShellCmd              ; SI = typed line
        jc   @@quit
        cmp  EscQuit, 0
        jne  @@quit
        jmp  @@loop
@@quit: call ClrAll                ; clean DOS screen, prompt at the top
        ret
ShellMain ENDP

; ShellCmd: SI = command line.  CF=1 -> leave command mode.
ShellCmd PROC
        call ClearRequest
        call SkipSpaces
        cmp  byte ptr [si], 0
        je   @@ok
        mov  di, OFFSET wExit
        call MatchWord
        jnc  @@quit
        mov  di, OFFSET wAskSolve
        call MatchWord
        jnc  @@solve
        mov  di, OFFSET wAskDraw
        call MatchWord
        jnc  @@draw
        mov  di, OFFSET wDepask
        call MatchWord
        jnc  @@fix
        PRINT sUnknown
@@ok:   clc
        ret
@@quit: stc
        ret

@@solve:
        mov  ModePtr, OFFSET mSolve
        call SkipSpaces
        call TakeText
        jc   @@quit
        cmp  TextLen, 0
        je   @@ok                  ; nothing typed
        jmp  @@send

@@draw: mov  ModePtr, OFFSET mGenerate
        push si
        mov  si, OFFSET sDrawMark
        call AppendText
        pop  si
        mov  bx, TextLen           ; length of the marker
        push bx
        call SkipSpaces
        call TakeText
        pop  bx
        jc   @@quit
        cmp  TextLen, bx
        je   @@ok                  ; nothing typed
        jmp  @@send

@@fix:  mov  ModePtr, OFFSET mGenerate
        call SkipSpaces
        cmp  byte ptr [si], 0
        jne  @@fname
        cmp  OneShot, 0
        jne  @@ok
        mov  di, OFFSET LineBuf    ; file name on the next line
        mov  cx, 79
        call GetLineK
        jc   @@quit
        jcxz @@ok
        call SkipSpaces
@@fname:
        mov  di, OFFSET FileName
        mov  cx, 79
        call CopyToken
        push si
        mov  si, OFFSET FileName
        call FileExists
        pop  si
        jc   @@miss
        push si
        mov  si, OFFSET sFixMark
        call AppendText
        mov  si, OFFSET FileName
        call AppendText
        mov  si, OFFSET sCRLF
        call AppendText
        pop  si
        call SkipSpaces
        call AppendText            ; notes after the file name, if any
        jmp  @@send

@@miss: PRINT sNotFound
        mov  si, OFFSET FileName
        call PutZ
        PRINT sCRLF
        mov  ExitCode, 2
        clc
        ret

@@send: call Transact
        clc
        ret
ShellCmd ENDP

; TakeText: SI = text typed after the command (may be empty). It becomes
;           the first line; in the interactive loop more lines follow
;           until an empty line.  CF=1 -> ESC.
TakeText PROC
        cmp  byte ptr [si], 0
        je   @@more
        call AppendText
        mov  si, OFFSET sCRLF
        call AppendText
@@more: cmp  OneShot, 0
        jne  @@x
        call ReadLong
        ret
@@x:    clc
        ret
TakeText ENDP

; ReadLong: add lines to TextBuf until an empty line. Lines may be longer
;           than the screen (up to MAXTEXT in total).  CF=1 -> ESC.
ReadLong PROC
@@line: mov  cx, MAXTEXT
        sub  cx, TextLen
        cmp  cx, 2
        jbe  @@done
        sub  cx, 2                 ; room for CR LF
        mov  di, OFFSET TextBuf
        add  di, TextLen
        call GetLineK
        jc   @@esc
        jcxz @@done
        mov  di, OFFSET TextBuf
        add  di, TextLen
        add  di, cx
        mov  al, CR
        stosb
        mov  al, LF
        stosb
        mov  byte ptr [di], 0
        sub  di, OFFSET TextBuf
        mov  TextLen, di
        jmp  @@line
@@done: clc
        ret
@@esc:  stc
        ret
ReadLong ENDP

; AppendText: add zstring SI to TextBuf (stops at MAXTEXT)
AppendText PROC
        push ax
        push di
        mov  di, OFFSET TextBuf
        add  di, TextLen
@@l:    lodsb
        or   al, al
        jz   @@d
        cmp  TextLen, MAXTEXT
        jae  @@l
        stosb
        inc  TextLen
        jmp  @@l
@@d:    mov  byte ptr [di], 0
        pop  di
        pop  ax
        ret
AppendText ENDP

; GetLineK: read one line from the BIOS keyboard into DI (max CX chars).
;   The line may wrap over several screen rows; Backspace works across
;   them. Returns SI = DI, CX = length, zero-terminated.
;   ESC -> CF=1, EscQuit=1.
GetLineK PROC
        mov  LkStart, di
        mov  LkMax, cx
        mov  LkLen, 0
@@key:  xor  ah, ah
        int  16h                   ; AL = character
        cmp  al, ESCKEY
        je   @@esc
        cmp  al, CR
        je   @@enter
        cmp  al, 8
        je   @@bs
        cmp  al, 9
        jne  @@chr
        mov  al, ' '               ; TAB -> space
@@chr:  cmp  al, ' '
        jb   @@key                 ; other control / extended keys
        cmp  al, 7Eh
        ja   @@key
        mov  bx, LkLen
        cmp  bx, LkMax
        jae  @@full
        mov  di, LkStart
        mov  [bx+di], al
        inc  LkLen
        mov  dl, al
        mov  ah, 02h
        int  21h
        jmp  @@key
@@full: mov  dl, 7                 ; buffer full: beep
        mov  ah, 02h
        int  21h
        jmp  @@key
@@bs:   cmp  LkLen, 0
        je   @@key
        dec  LkLen
        call BackOne
        jmp  @@key
@@enter:
        PRINT sCRLF
        mov  si, LkStart
        mov  cx, LkLen
        mov  bx, si
        add  bx, cx
        mov  byte ptr [bx], 0
        clc
        ret
@@esc:  mov  EscQuit, 1
        mov  si, LkStart
        mov  byte ptr [si], 0
        xor  cx, cx
        stc
        ret
GetLineK ENDP

; BackOne: erase the character left of the cursor, also when the cursor
;          is at the start of a wrapped row.
BackOne PROC
        mov  ah, 0Fh
        int  10h                   ; AH = columns, BH = page
        mov  bl, ah
        mov  ah, 03h
        int  10h                   ; DH = row, DL = column
        or   dl, dl
        jz   @@up
        dec  dl
        jmp  @@set
@@up:   or   dh, dh
        jz   @@x
        dec  dh
        mov  dl, bl
        dec  dl
@@set:  mov  ah, 02h
        int  10h
        mov  ax, 0A20h             ; space, cursor does not move
        mov  cx, 1
        int  10h
@@x:    ret
BackOne ENDP

; MakePath: DI = CommDir + SI
MakePath PROC
        push si
        mov  si, OFFSET CommDir
        call StrCpy
        pop  si
        call StrCpy
        ret
MakePath ENDP

; NewSession: random-ish session id from the BIOS tick counter + time
NewSession PROC
        push es
        mov  ax, 40h
        mov  es, ax
        mov  ax, es:[6Eh]
        mov  bx, es:[6Ch]
        pop  es
        push bx
        push ax
        mov  ah, 2Ch               ; DOS time: CX=hh:mm DX=ss:hs
        int  21h
        pop  ax
        xor  ax, cx
        mov  di, OFFSET SessId
        call HexWord
        pop  ax
        xor  ax, dx
        call HexWord
        mov  byte ptr [di], 0
        ret
NewSession ENDP

; CheckConsole: IsConsole/DoPage = 1 if stdout is the screen
CheckConsole PROC
        mov  ax, 4400h
        mov  bx, 1
        int  21h
        jc   @@no
        test dl, 80h               ; device?
        jz   @@no
        test dl, 02h               ; console output device?
        jz   @@no
        mov  IsConsole, 1
        mov  DoPage, 1
@@no:   ret
CheckConsole ENDP

; GetCwd: CwdBuf = "X:\path"
GetCwd PROC
        mov  ah, 19h
        int  21h
        add  al, 'A'
        mov  CwdBuf, al
        mov  byte ptr CwdBuf+1, ':'
        mov  byte ptr CwdBuf+2, '\'
        mov  si, OFFSET CwdBuf+3
        xor  dl, dl
        mov  ah, 47h
        int  21h
        jnc  @@ok
        mov  byte ptr CwdBuf+3, 0
@@ok:   ret
GetCwd ENDP

; =====================================================================
;  Small utilities
; =====================================================================
GetTicks PROC                      ; AX = BIOS tick counter (low word)
        push es
        mov  ax, 40h
        mov  es, ax
        mov  ax, es:[6Ch]
        pop  es
        ret
GetTicks ENDP

DeleteFile PROC                    ; DX = path, errors ignored
        push ax
        mov  ah, 41h
        int  21h
        pop  ax
        ret
DeleteFile ENDP

ClrScr PROC
        cmp  IsConsole, 0
        je   @@x
        mov  ax, 0600h
        mov  bh, 07h
        xor  cx, cx
        mov  dx, 184Fh
        int  10h
        mov  ax, 0600h             ; blue title bar, rows 0-2
        mov  bh, 1Fh
        xor  cx, cx
        mov  dx, 0227h
        int  10h
        mov  ah, 02h
        xor  bh, bh
        xor  dx, dx
        int  10h
@@x:    ret
ClrScr ENDP

; ClrAll: whole screen back to normal DOS colours, cursor top-left
ClrAll PROC
        cmp  IsConsole, 0
        jne  @@con
        PRINT sCRLF                ; redirected output: just end the line
        ret
@@con:  mov  ax, 0600h
        mov  bh, 07h
        xor  cx, cx
        mov  dx, 184Fh
        int  10h
        mov  ah, 02h
        xor  bh, bh
        xor  dx, dx
        int  10h
        ret
ClrAll ENDP

PressKey PROC
        PRINT sAnyKey
        call GetKey
        ret
PressKey ENDP

GetKey PROC                        ; AL = key (stdin, no echo)
        mov  ah, 08h
        int  21h
        or   al, al
        jnz  @@x
        mov  ah, 08h               ; extended key: swallow scan code
        int  21h
        xor  al, al
@@x:    ret
GetKey ENDP

UpCase PROC
        cmp  al, 'a'
        jb   @@x
        cmp  al, 'z'
        ja   @@x
        sub  al, 20h
@@x:    ret
UpCase ENDP

; ReadLine: buffered keyboard line.  SI = text (trimmed), CX = length
ReadLine PROC
        mov  dx, OFFSET InBuf
        mov  ah, 0Ah
        int  21h
        xor  ch, ch
        mov  cl, InBuf+1
        mov  si, OFFSET InBuf+2
        mov  bx, si
        add  bx, cx
        mov  byte ptr [bx], 0
        PRINT sCRLF
@@trim: jcxz @@x                   ; drop leading blanks / stray LF
        cmp  byte ptr [si], ' '
        ja   @@x
        inc  si
        dec  cx
        jmp  @@trim
@@x:    ret
ReadLine ENDP

; CopyToken: copy non-blank chars SI -> DI (max CX), zero-terminate
CopyToken PROC
@@l:    mov  al, [si]
        cmp  al, ' '
        jbe  @@d
        jcxz @@skip
        mov  [di], al
        inc  di
        dec  cx
@@skip: inc  si
        jmp  @@l
@@d:    mov  byte ptr [di], 0
        ret
CopyToken ENDP

SkipSpaces PROC
@@l:    cmp  byte ptr [si], ' '
        je   @@n
        cmp  byte ptr [si], 9
        jne  @@x
@@n:    inc  si
        jmp  @@l
@@x:    ret
SkipSpaces ENDP

StrLen PROC                        ; SI -> CX
        push si
        xor  cx, cx
@@l:    cmp  byte ptr [si], 0
        je   @@d
        inc  si
        inc  cx
        jmp  @@l
@@d:    pop  si
        ret
StrLen ENDP

StrCpy PROC                        ; SI -> DI, DI left on terminator
        push ax
@@l:    lodsb
        stosb
        or   al, al
        jnz  @@l
        dec  di
        pop  ax
        ret
StrCpy ENDP

; StrPrefix: CF=0 if string SI starts with zstring DI (case-insens.)
StrPrefix PROC
        push si
        push di
@@l:    mov  ah, [di]
        or   ah, ah
        jz   @@yes
        mov  al, [si]
        call UpCase
        xchg al, ah
        call UpCase
        cmp  al, ah
        jne  @@no
        inc  si
        inc  di
        jmp  @@l
@@yes:  pop  di
        pop  si
        clc
        ret
@@no:   pop  di
        pop  si
        stc
        ret
StrPrefix ENDP

; StrEqual: CF=0 if zstrings SI and DI are equal (case-insensitive)
StrEqual PROC
        push si
        push di
@@l:    mov  al, [si]
        call UpCase
        mov  ah, al
        mov  al, [di]
        call UpCase
        cmp  al, ah
        jne  @@no
        or   al, al
        jz   @@yes
        inc  si
        inc  di
        jmp  @@l
@@yes:  pop  di
        pop  si
        clc
        ret
@@no:   pop  di
        pop  si
        stc
        ret
StrEqual ENDP

PutZ PROC                          ; print zstring SI to stdout
        push ax
        push bx
        push cx
        push dx
        call StrLen
        jcxz @@d
        mov  dx, si
        mov  bx, 1
        mov  ah, 40h
        int  21h
@@d:    pop  dx
        pop  cx
        pop  bx
        pop  ax
        ret
PutZ ENDP

FWriteZ PROC                       ; write zstring SI to OutHandle
        call StrLen
        jcxz @@d
        mov  dx, si
        mov  bx, OutHandle
        mov  ah, 40h
        int  21h
@@d:    ret
FWriteZ ENDP

HexWord PROC                       ; AX -> 4 hex chars at DI
        push cx
        mov  cx, 4
@@l:    push cx
        mov  cl, 4
        rol  ax, cl
        pop  cx
        push ax
        and  al, 0Fh
        add  al, '0'
        cmp  al, '9'
        jbe  @@s
        add  al, 7
@@s:    mov  [di], al
        inc  di
        pop  ax
        loop @@l
        pop  cx
        ret
HexWord ENDP

PrintNum PROC                      ; print AX as unsigned decimal
        push ax
        push bx
        push cx
        push dx
        xor  cx, cx
        mov  bx, 10
@@d:    xor  dx, dx
        div  bx
        push dx
        inc  cx
        or   ax, ax
        jnz  @@d
@@p:    pop  dx
        add  dl, '0'
        mov  ah, 02h
        int  21h
        loop @@p
        pop  dx
        pop  cx
        pop  bx
        pop  ax
        ret
PrintNum ENDP

        END MAIN
