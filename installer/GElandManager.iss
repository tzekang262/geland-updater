#ifndef AppVersion
  #error AppVersion is required
#endif
#ifndef BinaryPath
  #error BinaryPath is required
#endif

[Setup]
AppId={{B8404537-FA36-4822-ADAF-6D7DC827E118}
AppName=GEland 漢化管理器
AppVersion={#AppVersion}
AppPublisher=GEland
AppPublisherURL=https://tzekang262.github.io/geland-market/
DefaultDirName={localappdata}\Programs\GElandManager
DefaultGroupName=GEland
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=GElandManager-Setup-{#AppVersion}
OutputDir=..\dist\installer
SetupIconFile=..\assets\geland.ico
UninstallDisplayIcon={app}\GEland 漢化管理器.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
CloseApplicationsFilter=GEland 漢化管理器.exe
RestartApplications=no
SetupLogging=yes
DisableWelcomePage=no

[Languages]
Name: "zhTW"; MessagesFile: "ChineseTraditional.isl"

[Messages]
WelcomeLabel2=此程式將安裝 GEland 漢化管理器，並建立桌面及開始選單捷徑。%n%n一般玩家不需要登入。安裝完成後，可選擇遊戲目錄及要安裝的漢化檔案。
FinishedLabel=GEland 漢化管理器已安裝完成。%n%n桌面捷徑已建立，之後請從桌面開啟；程式更新後仍使用同一捷徑。

[Tasks]
Name: "desktopicon"; Description: "建立桌面捷徑"; Flags: checkedonce

[Files]
Source: "{#BinaryPath}"; DestDir: "{app}"; DestName: "GEland 漢化管理器.exe"; Flags: ignoreversion

[Icons]
Name: "{autodesktop}\GEland 漢化管理器"; Filename: "{app}\GEland 漢化管理器.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{autoprograms}\GEland\GEland 漢化管理器"; Filename: "{app}\GEland 漢化管理器.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\GEland 漢化管理器.exe"; Description: "啟動 GEland 漢化管理器"; Flags: nowait postinstall skipifsilent

[Code]
function JsonQuote(Value: String): String;
var I: Integer; C: Char;
begin
  Result := '"';
  for I := 1 to Length(Value) do begin
    C := Value[I];
    if C = '\' then Result := Result + '\\'
    else if C = '"' then Result := Result + '\"'
    else if (Ord(C) < 32) or (Ord(C) > 126) then Result := Result + '\u' + Format('%.4x', [Ord(C)])
    else Result := Result + C;
  end;
  Result := Result + '"';
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Folder, State: String;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('desktopicon') then begin
    Folder := ExpandConstant('{localappdata}\GElandManager');
    ForceDirectories(Folder);
    State := '{"schema":1,"version":"{#AppVersion}","target":' +
      JsonQuote(ExpandConstant('{app}\GEland 漢化管理器.exe')) + ',"path":' +
      JsonQuote(ExpandConstant('{autodesktop}\GEland 漢化管理器.lnk')) + ',"notified":true}';
    if not SaveStringToFile(Folder + '\desktop-shortcut.json', State, False) then
      Log('Desktop registration could not be saved; player data is preserved');
  end;
end;
