@echo off
chcp 65001 >nul
title MilesDental - Servidor (no cerrar)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo  Primero ejecuta instalar.bat
  pause
  exit /b 1
)
".venv\Scripts\python.exe" iniciar.py %*
pause
