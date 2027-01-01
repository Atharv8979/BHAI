[Setup]
AppName=BHAI
AppVersion=0.1
DefaultDirName={localappdata}\BHAI
PrivilegesRequired=lowest
OutputBaseFilename=BHAI-Setup
[Files]
Source: "..\dist\BHAI\*"; DestDir: "{app}"; Flags: recursesubdirs
[Icons]
Name: "{autoprograms}\BHAI"; Filename: "{app}\BHAI.exe"
Name: "{autodesktop}\BHAI"; Filename: "{app}\BHAI.exe"
