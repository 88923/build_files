; NSIS installer template
; Placeholders: {{APP_NAME}}, {{APP_VERSION}}, {{COMPANY_NAME}}, {{COPYRIGHT}}, {{AUTHOR}}, {{WEBSITE}}, {{UNINSTALL_KEY}}, {ICON_FILE}

!include MUI2.nsh
!include LogicLib.nsh
!include nsDialogs.nsh

Name "{{APP_NAME}} {{APP_VERSION}}"
OutFile "{{APP_NAME}}_Setup.exe"
InstallDir "$PROGRAMFILES\\{{COMPANY_NAME}}\\{{APP_NAME}}"
ShowInstDetails show
ShowUninstDetails show

; undef in case the symbol was defined previously (prevents redefinition error)
!ifdef MUI_ICON
  !undef MUI_ICON
!endif
!ifdef MUI_UNICON
  !undef MUI_UNICON
!endif
!define MUI_ICON "{ICON_FILE}"
!define MUI_UNICON "{ICON_FILE}"
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE.txt"

; Custom options page (install scope, desktop shortcut, file association)
Page custom FileOptionsCreate FileOptionsLeave

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

; -- Supported installer UI languages (add or remove as needed) --
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Swedish"
!insertmacro MUI_LANGUAGE "German"

Var Dialog
Var FileAssocChecked
Var DesktopChecked
Var RadioCurrent
Var RadioAll
Var InstallScope

Function .onInit
  ; Default install scope: 0 = current user, 1 = all users
  StrCpy $InstallScope 1
  StrCpy $FileAssocChecked 1
  StrCpy $DesktopChecked 1
FunctionEnd

; Options page: install scope, shortcuts and file association
Function FileOptionsCreate
  nsDialogs::Create 1018
  Pop $Dialog
  ${If} $Dialog == error
    Abort
  ${EndIf}

  ; Install scope radio buttons
  ${NSD_CreateLabel} 10u 10u 100% 12u "Install for:"
  Pop $0
  ${NSD_CreateRadioButton} 10u 26u 100% 12u "Current user (no admin required)"
  Pop $RadioCurrent
  ${NSD_CreateRadioButton} 10u 42u 100% 12u "All users (requires admin, installs to Program Files)"
  Pop $RadioAll
  ; Default to All Users
  ${NSD_SetState} $RadioAll 1

  ; Desktop shortcut checkbox
  ${NSD_CreateCheckbox} 10u 64u 100% 12u "Create Desktop shortcut"
  Pop $DesktopChecked
  ${NSD_SetState} $DesktopChecked 1

  ; File association checkbox and related UI are injected only when the
  ; build script needs them. The build will inject the NSIS UI/checkbox
  ; and related code at the placeholder below. Leaving this placeholder
  ; on its own line ensures multi-line injections don't break surrounding
  ; comments or produce stray tokens in the final script.
  
  {{FILE_ASSOC_SECTION}}

  nsDialogs::Show
FunctionEnd

Function FileOptionsLeave
  ; read states of radio buttons
  ${NSD_GetState} $RadioAll $0
  StrCmp $0 1 0 +2
    StrCpy $InstallScope 1
  ${NSD_GetState} $RadioCurrent $0
  StrCmp $0 1 0 +2
    StrCpy $InstallScope 0

  ${NSD_GetState} $DesktopChecked $0
  StrCmp $0 1 0 +2
    StrCpy $DesktopChecked 1
  StrCmp $0 0 0 +2
    StrCpy $DesktopChecked 0

  ${NSD_GetState} $FileAssocChecked $0
  StrCmp $0 1 0 +2
    StrCpy $FileAssocChecked 1
  StrCmp $0 0 0 +2
    StrCpy $FileAssocChecked 0

  ; Choose default install dir depending on scope
  ${If} $InstallScope == 1
    ; all users -> Program Files
    StrCpy $INSTDIR "$PROGRAMFILES\\{{COMPANY_NAME}}\\{{APP_NAME}}"
  ${Else}
    ; current user -> LocalAppData (per-user install)
    StrCpy $INSTDIR "$LOCALAPPDATA\\Programs\\{{COMPANY_NAME}}\\{{APP_NAME}}"
  ${EndIf}
FunctionEnd

Section "Install"
  SetOutPath "$INSTDIR"
  ; create uninstaller early so uninstall code is available
  WriteUninstaller "$INSTDIR\\{{APP_NAME}}_Uninstall.exe"
  ; Copy application files from the staged application folder created by the build
  SetOverwrite on
  File /r "{{APP_NAME}}\\*.*"
  ; Create Start Menu shortcuts
  CreateDirectory "$SMPROGRAMS\\{{COMPANY_NAME}}\\{{APP_NAME}}"
  CreateShortCut "$SMPROGRAMS\\{{COMPANY_NAME}}\\{{APP_NAME}}\\{{APP_NAME}}.lnk" "$INSTDIR\\{{APP_NAME}}.exe" ""
  CreateShortCut "$SMPROGRAMS\\{{COMPANY_NAME}}\\{{APP_NAME}}\\Uninstall {{APP_NAME}}.lnk" "$INSTDIR\\{{APP_NAME}}_Uninstall.exe" ""

  ; Desktop shortcut (optional)
  ${If} $DesktopChecked == 1
    CreateShortCut "$DESKTOP\\{{APP_NAME}}.lnk" "$INSTDIR\\{{APP_NAME}}.exe" ""
  ${EndIf}

  ; Write uninstall registry entries (HKLM for all-users, HKCU for per-user)
  ; Use a sanitized uninstall key ({{UNINSTALL_KEY}}) to keep registry keys stable
  ${If} $InstallScope == 1
    ; all users
    WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "DisplayName" "{{APP_NAME}}"
    WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "UninstallString" "$INSTDIR\\{{APP_NAME}}_Uninstall.exe"
    WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "DisplayIcon" "$INSTDIR\\{{APP_NAME}}.exe"
    WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "DisplayVersion" "{{APP_VERSION}}"
    WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "Publisher" "{{COMPANY_NAME}}"
  ${Else}
    ; per-user uninstall info
    WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "DisplayName" "{{APP_NAME}}"
    WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "UninstallString" "$INSTDIR\\{{APP_NAME}}_Uninstall.exe"
    WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "DisplayIcon" "$INSTDIR\\{{APP_NAME}}.exe"
    WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "DisplayVersion" "{{APP_VERSION}}"
    WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}" "Publisher" "{{COMPANY_NAME}}"
  ${EndIf}
SectionEnd

Function .onInstSuccess
  ; Create file association if checkbox set
  ${If} $FileAssocChecked == 1
    ; File association write blocks are injected here. The build script will
    ; replace the placeholders with per-extension registry commands for both
    ; system-wide (HKCR) and per-user (HKCU) registration.
    {{FILE_ASSOC_WRITE_SYS}}
    {{FILE_ASSOC_WRITE_USER}}
  ${EndIf}
FunctionEnd

Section "Uninstall"
  Delete "$INSTDIR\\{{APP_NAME}}.exe"
  Delete "$INSTDIR\\{{APP_NAME}}_Uninstall.exe"
  RMDir /r "$INSTDIR"
  ; Remove Start Menu shortcuts
  Delete "$SMPROGRAMS\\{{COMPANY_NAME}}\\{{APP_NAME}}\\{{APP_NAME}}.lnk"
  Delete "$SMPROGRAMS\\{{COMPANY_NAME}}\\{{APP_NAME}}\\Uninstall {{APP_NAME}}.lnk"
  RMDir "$SMPROGRAMS\\{{COMPANY_NAME}}\\{{APP_NAME}}"
  ; Remove file association (try both system and per-user locations)
  ; The specific DeleteRegKey lines are injected by the build script so that
  ; all configured extensions are removed on uninstall.
  {{FILE_ASSOC_DELETE}}
  ; Remove Uninstall registration entries for both sanitized and legacy keys
  DeleteRegKey HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}"
  DeleteRegKey HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}"
  ; Also remove Wow6432Node equivalents (32-bit on 64-bit)
  DeleteRegKey HKLM "Software\\Wow6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}"
  DeleteRegKey HKCU "Software\\Wow6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{UNINSTALL_KEY}}"
  ; Backwards-compat: attempt to remove any legacy keys keyed by raw app name
  DeleteRegKey HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{APP_NAME}}"
  DeleteRegKey HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{APP_NAME}}"
  DeleteRegKey HKLM "Software\\Wow6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{APP_NAME}}"
  DeleteRegKey HKCU "Software\\Wow6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{APP_NAME}}"
SectionEnd

; End of template

