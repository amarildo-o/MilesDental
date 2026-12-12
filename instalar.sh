#!/usr/bin/env bash
# Instalación de MilesDental en Linux (o Mac)
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "No se encontró python3. En Ubuntu/Debian: sudo apt install python3 python3-venv"
  exit 1
fi

echo "Creando entorno de Python..."
if ! python3 -m venv .venv; then
  echo
  echo "No se pudo crear el entorno. En Ubuntu/Debian instala:  sudo apt install python3-venv"
  exit 1
fi

echo "Instalando dependencias (necesita internet solo esta vez)..."
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements.txt

echo
echo "Listo. Ejecuta ./iniciar.sh para abrir MilesDental, o ./demo.sh para probarlo con datos de ejemplo."
