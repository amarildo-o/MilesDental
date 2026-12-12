#!/usr/bin/env bash
# Arranca MilesDental con tus datos reales (carpeta ./datos)
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Primero ejecuta ./instalar.sh"
  exit 1
fi
exec .venv/bin/python iniciar.py "$@"
