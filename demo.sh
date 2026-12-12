#!/usr/bin/env bash
# Abre MilesDental con datos de ejemplo, en una carpeta aparte (./datos_demo).
# No toca tus datos reales. Para empezar de cero:  ./demo.sh --reiniciar
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Primero ejecuta ./instalar.sh"
  exit 1
fi
if [ "$1" = "--reiniciar" ]; then
  rm -rf datos_demo
  shift
fi
export DENTALOCAL_DATOS="$PWD/datos_demo"
.venv/bin/python cargar_demo.py "$DENTALOCAL_DATOS"
echo
echo "Usuarios de ejemplo:  admin / admin123   carlos / carlos123   marta / marta123"
echo
exec .venv/bin/python iniciar.py --puerto 5001 "$@"
