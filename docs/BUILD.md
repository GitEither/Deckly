# Build on Windows x64

Use CPython 3.13 x64, PowerShell and the Microsoft Edge WebView2 Runtime. Run from the repository root in a writable folder. The first dependency install requires internet access.

```powershell
Set-Location src
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python deckly.py
```

Close the development window before packaging.

```powershell
.\build.ps1
```

The executable is src/dist/Deckly.exe. This portable build uses the installed WebView2 runtime and extracts Python components to a temporary directory on startup. It is unsigned. The optional login setting exists only for packaged builds and writes the current user's Run key. Disable it before moving the file.

Для сборки нужны Windows x64, Python 3.13, PowerShell и WebView2. Выполните команды выше из корневой папки. Перед сборкой закройте окно приложения. Результат появится в src/dist/Deckly.exe.
