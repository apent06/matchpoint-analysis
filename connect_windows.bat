@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import requests, openpyxl, fastapi, httpx, sklearn, uvicorn, numpy" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
echo Open http://127.0.0.1:8001 in your browser once the server starts.
".venv\Scripts\python.exe" connect.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check the error above and the Python setup in README.md.
pause
exit /b 1
