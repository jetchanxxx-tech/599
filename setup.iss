; 直播文字监控 - Inno Setup 安装脚本

[Setup]
AppName=直播文字监控
AppVersion=1.0
DefaultDirName={autopf}\直播文字监控
DefaultGroupName=直播文字监控
OutputDir=.\installer
OutputBaseFilename=直播文字监控_Setup_v1.0
Compression=lzma2
SolidCompression=yes
Uninstallable=yes
UninstallDisplayName=直播文字监控
WizardStyle=modern

[Files]
Source: "dist\直播文字监控.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{commondesktop}\直播文字监控"; Filename: "{app}\直播文字监控.exe"
Name: "{group}\直播文字监控"; Filename: "{app}\直播文字监控.exe"
Name: "{group}\卸载直播文字监控"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\直播文字监控.exe"; Description: "启动直播文字监控"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup: Boolean;
begin
  // 检查系统 Chrome 是否安装
  if not FileExists(ExpandConstant('{pf}\Google\Chrome\Application\chrome.exe')) and
     not FileExists(ExpandConstant('{localappdata}\Google\Chrome\Application\chrome.exe')) then
  begin
    MsgBox('未检测到 Google Chrome 浏览器，请先安装 Chrome。', mbError, MB_OK);
    Result := False;
    Exit;
  end;
  Result := True;
end;
