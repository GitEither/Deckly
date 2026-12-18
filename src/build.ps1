$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python -m PyInstaller --clean --noconfirm --onefile --windowed --name Deckly --icon web/icon.ico --add-data "web:web" --add-data "default.json:." --exclude-module playwright --exclude-module black --exclude-module tkinter --hidden-import webview.platforms.edgechromium deckly.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
