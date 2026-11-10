$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$devRoot = Join-Path $env:LOCALAPPDATA 'SkelloMoney-Dev'
$python = Join-Path $devRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Installer requirements-build.txt dans %LOCALAPPDATA%\SkelloMoney-Dev\.venv (voir README).' }
& $python -m PyInstaller --noconfirm --clean --onefile --windowed --name SkelloMoney --icon (Join-Path $PSScriptRoot 'assets/logo.ico') --add-data ((Join-Path $PSScriptRoot 'assets') + ';assets') --workpath (Join-Path $devRoot 'build') --specpath $devRoot --distpath (Join-Path $PSScriptRoot 'dist') --collect-all tzdata --collect-data icalendar --collect-data recurring_ical_events (Join-Path $PSScriptRoot 'interface.py')
if ($LASTEXITCODE -ne 0) { throw 'La compilation a echoue.' }
