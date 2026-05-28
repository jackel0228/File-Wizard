[Setup]
AppName=File Wizard
AppVersion=0.1.0
AppVerName=File Wizard 0.1.0
DefaultDirName={pf}\File Wizard
DefaultGroupName=File Wizard
OutputBaseFilename=FileWizardInstaller
OutputDir=installer\output
Compression=lzma
SolidCompression=yes
Uninstallable=yes
DisableProgramGroupPage=no
DisableReadyPage=no
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\FileWizard.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\File Wizard"; Filename: "{app}\FileWizard.exe"
Name: "{group}\Uninstall File Wizard"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\FileWizard.exe"; Description: "Launch File Wizard"; Flags: nowait postinstall skipifsilent
