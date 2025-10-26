# Installeer .NET SDK 8 LTS in user-profiel
$script = "$env:TEMP\dotnet-install.ps1"
Invoke-WebRequest "https://dot.net/v1/dotnet-install.ps1" -OutFile $script
$installDir = "$env:LOCALAPPDATA\Microsoft\dotnet"
& powershell -NoProfile -ExecutionPolicy Bypass -File $script -Channel 8.0 -InstallDir $installDir
$env:PATH = "$installDir;$env:PATH"
dotnet --info
