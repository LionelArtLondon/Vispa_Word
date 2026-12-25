@echo off
setlocal
cd /d "%~dp0"
set PYTHONPATH=%~dp0
if exist "%~dp0.venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" -m vispa_word %*
) else (
  start "" pythonw -m vispa_word %*
)
