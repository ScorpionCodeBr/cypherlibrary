; CypherLibrary (LIV) — instalador para Windows (NSIS, MUI2, pt-BR).
;
; Instalação por usuário, sem pedir administrador: o programa fica em
; %LOCALAPPDATA%\Programs\CypherLibrary e a prateleira (os livros da
; pessoa) em %LOCALAPPDATA%\CypherLibrary. Desinstalar remove o
; programa e os atalhos, mas PRESERVA a prateleira.
;
; Defines esperados do builder (scripts/build_windows_installer.py):
;   VERSION   versão, ex. 0.1.3
;   PAYLOAD   pasta com os arquivos do aplicativo (pyz, python\, .cmd)
;   OUTFILE   caminho do .exe gerado
;   ICON      caminho do liv.ico
;   LICENSE   caminho do arquivo de licença

Unicode True
; Instalador 64 bits: o payload já é Python amd64, e o alvo do LIV
; é o Windows atual (10/11 x64). Um instalador x86 só acrescentava
; a camada de compatibilidade sem servir a nenhum payload nosso.
Target amd64-unicode
RequestExecutionLevel user
SetCompressor /SOLID lzma

!ifndef VERSION
  !define VERSION "0.36.0"
!endif

Name "CypherLibrary (LIV)"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\CypherLibrary"
InstallDirRegKey HKCU "Software\CypherLibrary" "InstallLocation"
ShowInstDetails show
ShowUninstDetails show

!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_ABORTWARNING

!define MUI_WELCOMEPAGE_TITLE "Bem-vindo ao LIV, sua biblioteca descentralizada e colaborativa"
!define MUI_WELCOMEPAGE_TEXT "Este assistente instala o LIV no seu computador, passo a passo.$\r$\n$\r$\nO LIV é uma biblioteca que mora nos computadores das pessoas, sem servidor de uma grande empresa no meio: você guarda livros, lê, comenta, segue curadores e escreve — e outras prateleiras replicam o que você guarda.$\r$\n$\r$\nNão precisa ser administrador nem instalar nenhum outro programa: tudo o que o LIV precisa vem dentro deste instalador. Ao final, um ícone do LIV fica na sua área de trabalho.$\r$\n$\r$\nClique em Avançar para continuar."
!define MUI_FINISHPAGE_TITLE "O LIV foi instalado"
!define MUI_FINISHPAGE_TEXT "Pronto! O ícone do LIV está na sua área de trabalho e no menu Iniciar.$\r$\n$\r$\nAo abrir, o LIV aparece na janela dele, em português, só na sua máquina — e funciona sem internet. Seus livros ficam guardados na sua prateleira, na sua pasta de usuário; desinstalar o programa um dia não apaga a sua prateleira.$\r$\n$\r$\nLivros livres, guardados por todos."
!define MUI_FINISHPAGE_RUN_TEXT "Abrir o LIV agora"
!define MUI_FINISHPAGE_RUN_FUNCTION "AbrirLivAgora"
!define MUI_UNWELCOMEPAGE_TITLE "Desinstalar o LIV"
!define MUI_UNWELCOMEPAGE_TEXT "Este assistente remove o programa LIV e os atalhos dele.$\r$\n$\r$\nA sua prateleira — seus livros, notas e coleções, guardados em %LOCALAPPDATA%\CypherLibrary — NÃO será apagada. Se você instalar o LIV de novo um dia, ela estará lá esperando.$\r$\n$\r$\nClique em Avançar para continuar."

!include "MUI2.nsh"
!include "FileFunc.nsh"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${LICENSE}"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "PortugueseBR"

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1046 "ProductName" "CypherLibrary (LIV)"
VIAddVersionKey /LANG=1046 "FileDescription" "Instalador do LIV, sua biblioteca descentralizada e colaborativa"
VIAddVersionKey /LANG=1046 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1046 "ProductVersion" "${VERSION}"


; ------------------------------------------------------------------
; Fechar o LIV em execução antes de gravar por cima dele.
;
; Caso real (2026-12-17): instalar por cima com o LIV aberto travava
; os arquivos do Python embutido (python\_bz2.pyd) e o usuário caía
; no diálogo cru "Erro ao abrir o arquivo pra gravação"
; (Abort/Retry/Ignore). O processo é o pythonw.exe do próprio
; $INSTDIR segurando as .pyd carregadas. Aqui ele é encerrado antes
; da extração — só processos cujo caminho fica dentro de $INSTDIR,
; nunca um Python qualquer da pessoa — sem reserva genérica
; por nome/módulo (isso derrubaria outros programas Python da
; pessoa); se algo ainda travar um arquivo, a pessoa recebe uma explicação em português simples com
; a chance de fechar o LIV e tentar de novo. Encerrar o leitor é
; seguro: a prateleira fica fora de $INSTDIR e não é tocada.
Function FecharLivEmExecucao
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 fim
  DetailPrint "Fechando o LIV, se ele estiver aberto..."
  ; O caminho vai por variável de ambiente: aspas, apóstrofo
  ; ou curingas no nome da pasta da pessoa não quebram o
  ; comando nem alargam o alvo. Só encerra processo cujo
  ; executável fica dentro de $INSTDIR — nunca outro Python
  ; da pessoa (o VOX, por exemplo, também é Python).
  System::Call 'Kernel32::SetEnvironmentVariable(t "LIV_INSTDIR", t "$INSTDIR")i'
  ExecWait 'powershell.exe -NoProfile -NonInteractive -Command "Get-Process -Name pythonw,python -ErrorAction SilentlyContinue | Where-Object { $$_.Path -and $$_.Path.StartsWith($$env:LIV_INSTDIR + [char]92, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force"'
  Sleep 800
  ; Ainda travado? Testa abrir para gravação um arquivo que o
  ; processo segura; se não abrir, explica em português e oferece
  ; tentar de novo, em vez do diálogo cru de arquivo travado.
  tentar:
  ClearErrors
  FileOpen $9 "$INSTDIR\python\_bz2.pyd" a
  IfErrors travado
  FileClose $9
  Goto fim
  travado:
  IfSilent cancelar
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "O LIV ainda está aberto e segurando os arquivos dele, então a instalação não consegue gravar por cima.$\r$\n$\r$\nFeche a janela do LIV (e qualquer outra janela dele) e clique em Repetir. Seus livros e sua prateleira não são tocados.$\r$\n$\r$\nSe preferir, clique em Cancelar, feche o LIV com calma e abra o instalador de novo." IDRETRY tentar
  cancelar:
  Abort "Instalação cancelada: feche o LIV e abra o instalador de novo. Nada foi alterado."
  fim:
FunctionEnd

Function un.FecharLivEmExecucao
  IfFileExists "$INSTDIR\python\pythonw.exe" 0 fim
  DetailPrint "Fechando o LIV, se ele estiver aberto..."
  ; O caminho vai por variável de ambiente: aspas, apóstrofo
  ; ou curingas no nome da pasta da pessoa não quebram o
  ; comando nem alargam o alvo. Só encerra processo cujo
  ; executável fica dentro de $INSTDIR — nunca outro Python
  ; da pessoa (o VOX, por exemplo, também é Python).
  System::Call 'Kernel32::SetEnvironmentVariable(t "LIV_INSTDIR", t "$INSTDIR")i'
  ExecWait 'powershell.exe -NoProfile -NonInteractive -Command "Get-Process -Name pythonw,python -ErrorAction SilentlyContinue | Where-Object { $$_.Path -and $$_.Path.StartsWith($$env:LIV_INSTDIR + [char]92, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force"'
  Sleep 800
  tentar:
  ClearErrors
  FileOpen $9 "$INSTDIR\python\_bz2.pyd" a
  IfErrors travado
  FileClose $9
  Goto fim
  travado:
  IfSilent cancelar
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "O LIV ainda está aberto e segurando os arquivos dele, então a desinstalação não consegue remover o programa.$\r$\n$\r$\nFeche a janela do LIV e clique em Repetir. Sua prateleira, com seus livros, não será apagada.$\r$\n$\r$\nSe preferir, clique em Cancelar, feche o LIV com calma e desinstale de novo." IDRETRY tentar
  cancelar:
  Abort "Desinstalação cancelada: feche o LIV e tente de novo. Nada foi removido."
  fim:
FunctionEnd

Section "LIV (obrigatório)" SecMain
  SectionIn RO
  Call FecharLivEmExecucao
  SetOutPath "$INSTDIR"
  ; Atualização sobre instalação existente: sobrescreve os arquivos do
  ; programa; a prateleira fica fora daqui e não é tocada.
  File /r "${PAYLOAD}\*.*"
  File "${ICON}"

  WriteUninstaller "$INSTDIR\Desinstalar.exe"

  ; Atalho sem janela preta: pythonw (sem console) roda o
  ; lançador, que só abre o navegador quando o leitor responde
  ; e mostra qualquer erro numa caixa em português.
  CreateShortcut "$DESKTOP\LIV — Biblioteca.lnk" \
    "$INSTDIR\python\pythonw.exe" '"$INSTDIR\liv_launcher.pyw"' \
    "$INSTDIR\liv.ico" 0
  CreateDirectory "$SMPROGRAMS\CypherLibrary (LIV)"
  CreateShortcut "$SMPROGRAMS\CypherLibrary (LIV)\LIV — Biblioteca.lnk" \
    "$INSTDIR\python\pythonw.exe" '"$INSTDIR\liv_launcher.pyw"' \
    "$INSTDIR\liv.ico" 0
  CreateShortcut "$SMPROGRAMS\CypherLibrary (LIV)\Desinstalar o LIV.lnk" \
    "$INSTDIR\Desinstalar.exe" "" "$INSTDIR\liv.ico" 0

  WriteRegStr HKCU "Software\CypherLibrary" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "DisplayName" "CypherLibrary (LIV)"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "DisplayIcon" "$INSTDIR\liv.ico"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "Publisher" "CypherLibrary"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "QuietUninstallString" '"$INSTDIR\Desinstalar.exe" /S'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary" \
    "EstimatedSize" "$0"
SectionEnd

Section "Uninstall"
  Call un.FecharLivEmExecucao
  Delete "$DESKTOP\LIV — Biblioteca.lnk"
  RMDir /r "$SMPROGRAMS\CypherLibrary (LIV)"
  ; Remove só o programa. A prateleira em %LOCALAPPDATA%\CypherLibrary
  ; é da pessoa e fica — dito na primeira página deste assistente.
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\CypherLibrary"
  DeleteRegKey HKCU "Software\CypherLibrary"
SectionEnd

Function AbrirLivAgora
  Exec '"$INSTDIR\python\pythonw.exe" "$INSTDIR\liv_launcher.pyw"'
FunctionEnd
