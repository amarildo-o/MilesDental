@echo off
chcp 65001 >nul
title Instalar MilesDental
cd /d "%~dp0"
echo.
echo  === Instalacion de MilesDental ===
echo.

set PY=
where py >nul 2>nul
if not errorlevel 1 set PY=py -3
if defined PY goto tengo_python
where python >nul 2>nul
if not errorlevel 1 set PY=python
if defined PY goto tengo_python
echo  No se encontro Python.
echo  Descargalo de https://www.python.org/downloads/ e instalalo
echo  marcando la casilla "Add python.exe to PATH". Luego vuelve a ejecutar este archivo.
pause
exit /b 1

:tengo_python

echo  Creando entorno de Python...
%PY% -m venv .venv || goto error
echo  Instalando dependencias (necesita internet solo esta vez)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error

echo.
echo  Abriendo el puerto 5000 en el Firewall de Windows para la red local...
echo  (si aparece un aviso de permisos, acepta; si falla, ver LEEME.md)
netsh advfirewall firewall add rule name="MilesDental" dir=in action=allow protocol=TCP localport=5000 profile=private,domain >nul 2>nul

echo.
echo  Listo. Usa "iniciar.bat" para abrir MilesDental.
pause
exit /b 0

:error
echo.
echo  Hubo un error durante la instalacion. Revisa los mensajes de arriba.
pause
exit /b 1
