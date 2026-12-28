[Setup]
AppId={{8D6B4A2F-5C91-4E37-A1B2-9F0E2D4C6A11}
AppName=Trỏ phượng hoàng
AppVersion=1.1.3
DefaultDirName={localappdata}\Programs\TroPhuongHoang
DefaultGroupName=Trỏ phượng hoàng
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableFinishedPage=yes
CloseApplications=yes
RestartApplications=no
SetupIconFile=..\assets\app_icon.ico
UninstallDisplayIcon={app}\TroPhuongHoang.exe
UninstallDisplayName=Trỏ phượng hoàng
OutputDir=..\release
OutputBaseFilename=Cai_Dat_Tro_Phuong_Hoang
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\TroPhuongHoang\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autodesktop}\Trỏ phượng hoàng"; Filename: "{app}\TroPhuongHoang.exe"; IconFilename: "{app}\TroPhuongHoang.exe"
Name: "{autoprograms}\Trỏ phượng hoàng\Trỏ phượng hoàng"; Filename: "{app}\TroPhuongHoang.exe"; IconFilename: "{app}\TroPhuongHoang.exe"
Name: "{autoprograms}\Trỏ phượng hoàng\Gỡ cài đặt Trỏ phượng hoàng"; Filename: "{uninstallexe}"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "TroPhuongHoang"; ValueData: """{app}\TroPhuongHoang.exe"" --autostart"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "ChuotDongDeThuong"; Flags: deletevalue uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"; ValueType: binary; ValueName: "TroPhuongHoang"; ValueData: "02 00 00 00 00 00 00 00 00 00 00 00"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"; ValueName: "ChuotDongDeThuong"; Flags: deletevalue uninsdeletevalue

[Run]
Filename: "{app}\TroPhuongHoang.exe"; Flags: nowait skipifsilent

[UninstallRun]
Filename: "{app}\TroPhuongHoang.exe"; Parameters: "--quit"; RunOnceId: "QuitTroPhuongHoang"; Flags: runhidden skipifdoesntexist
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /TN ""TroPhuongHoang"" /F"; RunOnceId: "DeleteTroPhuongHoangTask"; Flags: runhidden

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExistingExe: String;
  ResultCode: Integer;
begin
  ExistingExe := ExpandConstant('{app}\TroPhuongHoang.exe');
  if FileExists(ExistingExe) then
  begin
    Exec(ExistingExe, '--quit', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Sleep(500);
  end;
  Result := '';
end;
