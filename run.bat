@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
if exist "C:\py\python.exe" (
  "C:\py\python.exe" server\app.py
) else (
  python server\app.py
)
if errorlevel 1 pause
