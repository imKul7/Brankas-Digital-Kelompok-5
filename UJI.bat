@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Jalankan MULAI.bat terlebih dahulu.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m unittest -v test_brankas
pause
