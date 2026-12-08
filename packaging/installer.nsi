; STT Dictator per-user installer. Build with scripts\build-installer.ps1.
Unicode True
SetCompressor /SOLID lzma

!define PRODUCT_NAME "STT Dictator"
!define PRODUCT_VERSION "1.0.0"
!define PRODUCT_PUBLISHER "STT Dictator"
!define PRODUCT_EXE "STT Dictator.exe"
!define REGISTRY_KEY "Software\STTDictator"
!define RUN_VALUE "STTDictator"

!include "MUI2.nsh"
!cd ..

Name "${PRODUCT_NAME}"
OutFile "dist\STT-Dictator-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\STT Dictator"
InstallDirRegKey HKCU "${REGISTRY_KEY}" "InstallDir"
RequestExecutionLevel user
ShowInstDetails show
ShowUnInstDetails show

!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Welcome to STT Dictator"
!define MUI_WELCOMEPAGE_TEXT "This wizard will install STT Dictator for your Windows account.$\r$\n$\r$\nSystem-wide dictation runs from the system tray. Click Next to continue."
!define MUI_FINISHPAGE_TITLE "STT Dictator is ready"
!define MUI_FINISHPAGE_TEXT "Installation is complete. For offline transcription, follow README.txt to add whisper.cpp and a model, or configure a cloud provider.$\r$\n$\r$\nClick Finish to close this wizard."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${PRODUCT_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch STT Dictator"
!define MUI_UNFINISHPAGE_NOAUTOCLOSE

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!macro CLOSE_APPLICATION
  ; Use the app's named mutex so the wizard opens directly when it is not running.
  System::Call 'kernel32::OpenMutexW(i 0x00100000, i 0, w "Local\STTDictator-7F38B6C2") p.r0'
  StrCmp $0 0 close_finished
  System::Call 'kernel32::CloseHandle(p r0)'
  IfSilent close_application
  MessageBox MB_OKCANCEL|MB_ICONINFORMATION "STT Dictator is running. Click OK to close it and continue." IDOK close_application
    Abort
  close_application:
    nsExec::ExecToLog 'taskkill /IM "${PRODUCT_EXE}" /F'
    Sleep 750
  close_finished:
!macroend

Function .onInit
  !insertmacro CLOSE_APPLICATION
FunctionEnd

Function un.onInit
  !insertmacro CLOSE_APPLICATION
FunctionEnd

Section "STT Dictator (required)" SEC_APP
  SectionIn RO
  SetOverwrite on
  SetOutPath "$INSTDIR"
  File /r "dist\STT Dictator\*.*"
  File "/oname=README.txt" "README.md"

  ; Create editable per-user defaults without overwriting existing settings or keys.
  CreateDirectory "$APPDATA\STT Dictator"
  IfFileExists "$APPDATA\STT Dictator\config.toml" +2 0
    CopyFiles /SILENT "$INSTDIR\_internal\config.example.toml" "$APPDATA\STT Dictator\config.toml"
  IfFileExists "$APPDATA\STT Dictator\.env" +2 0
    CopyFiles /SILENT "$INSTDIR\_internal\.env.example" "$APPDATA\STT Dictator\.env"

  WriteRegStr HKCU "${REGISTRY_KEY}" "InstallDir" "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  CreateDirectory "$SMPROGRAMS\STT Dictator"
  CreateShortCut "$SMPROGRAMS\STT Dictator\STT Dictator.lnk" "$INSTDIR\${PRODUCT_EXE}" "" "$INSTDIR\${PRODUCT_EXE}" 0 "" "" "System-wide AI dictation"
  CreateShortCut "$SMPROGRAMS\STT Dictator\README.lnk" "$INSTDIR\README.txt"
  CreateShortCut "$SMPROGRAMS\STT Dictator\Uninstall.lnk" "$INSTDIR\Uninstall.exe"

  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "DisplayName" "${PRODUCT_NAME}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "DisplayVersion" "${PRODUCT_VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "Publisher" "${PRODUCT_PUBLISHER}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "DisplayIcon" "$INSTDIR\${PRODUCT_EXE}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator" "NoRepair" 1
SectionEnd

Section "Desktop shortcut" SEC_DESKTOP
  CreateShortCut "$DESKTOP\STT Dictator.lnk" "$INSTDIR\${PRODUCT_EXE}" "" "$INSTDIR\${PRODUCT_EXE}" 0 "" "" "System-wide AI dictation"
SectionEnd

Section /o "Launch STT Dictator at Windows startup" SEC_STARTUP
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${RUN_VALUE}" '"$INSTDIR\${PRODUCT_EXE}" --minimized'
SectionEnd

LangString DESC_SEC_APP ${LANG_ENGLISH} "Install the dictation app, Start Menu shortcuts, and configuration examples."
LangString DESC_SEC_DESKTOP ${LANG_ENGLISH} "Create an STT Dictator shortcut on your desktop."
LangString DESC_SEC_STARTUP ${LANG_ENGLISH} "Start STT Dictator automatically when you sign in to Windows."
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_APP} $(DESC_SEC_APP)
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} $(DESC_SEC_DESKTOP)
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_STARTUP} $(DESC_SEC_STARTUP)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  Delete "$DESKTOP\STT Dictator.lnk"
  RMDir /r "$SMPROGRAMS\STT Dictator"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${RUN_VALUE}"
  DeleteRegKey HKCU "${REGISTRY_KEY}"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\STTDictator"

  ; Remove only application-owned paths. Custom user files in $INSTDIR prevent RMDir.
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\${PRODUCT_EXE}"
  Delete "$INSTDIR\README.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"

  ; Deliberately preserve %APPDATA%\STT Dictator (config.toml, .env, models, logs).
SectionEnd
