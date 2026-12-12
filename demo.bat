@echo off
chcp 65001 >nul
title MilesDental - DEMO (no cerrar)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo  Primero ejecuta instalar.bat
  pause
  exit /b 1
)
if "%1"=="--reiniciar" rmdir /s /q datos_demo 2>nul
set DENTALOCAL_DATOS=%~dp0datos_demo
".venv\Scripts\python.exe" cargar_demo.py "%DENTALOCAL_DATOS%"
echo.
echo  Usuarios de ejemplo:  admin / admin123   carlos / carlos123   marta / marta123
echo.
".venv\Scripts\python.exe" iniciar.py --puerto 5001
pause
