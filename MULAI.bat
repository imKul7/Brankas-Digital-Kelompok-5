@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto gagal
)
".venv\Scripts\python.exe" -c "import cryptography, argon2, tkinter, customtkinter, pygame" >nul 2>nul
if errorlevel 1 (
  echo Memasang pustaka yang diperlukan...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto gagal
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto gagal
exit /b 0
:gagal
echo Gagal menjalankan. Pastikan Python 3.11 atau 3.12 terpasang dan internet tersedia saat instalasi pertama.
pause
exit /b 1
