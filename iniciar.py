"""Arranca MilesDental en la red local.

Uso:  python iniciar.py [--puerto 5000] [--solo-este-equipo]
"""
import argparse
import socket
import sys
import threading
import webbrowser

from waitress import serve

from dentalocal import create_app


def ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no envía nada; solo elige la interfaz de red
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description="Servidor de MilesDental")
    ap.add_argument("--puerto", type=int, default=5000)
    ap.add_argument("--solo-este-equipo", action="store_true",
                    help="No aceptar conexiones de otras computadoras")
    ap.add_argument("--sin-navegador", action="store_true")
    args = ap.parse_args()

    app = create_app()
    host = "127.0.0.1" if args.solo_este_equipo else "0.0.0.0"
    ip = ip_local()

    print("=" * 60)
    print("  MilesDental está funcionando")
    print(f"  En esta computadora:      http://localhost:{args.puerto}")
    if not args.solo_este_equipo:
        print(f"  Desde otras computadoras: http://{ip}:{args.puerto}")
    print(f"  Datos guardados en:       {app.config['DATA_DIR']}")
    print("  NO CIERRES ESTA VENTANA mientras se use el programa.")
    print("=" * 60)
    sys.stdout.flush()

    if not args.sin_navegador:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{args.puerto}")).start()
    serve(app, host=host, port=args.puerto, threads=8)


if __name__ == "__main__":
    main()
