"""Control de acceso por dirección IP.

La lista vacía significa que cualquier equipo de la red puede entrar (solo protege el inicio de sesión).
Si hay entradas, solo entran esos equipos. El propio servidor (localhost) siempre puede entrar.
Cada entrada puede ser una IP (192.168.0.20) o un rango (192.168.0.0/28).
"""
import ipaddress
import re

CLAVE = "ips_permitidas"
LOOPBACK = [ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")]


def entradas(texto):
    """Separa el texto por espacios, comas, punto y coma o saltos de línea."""
    return [t for t in re.split(r"[\s,;]+", texto or "") if t]


def parsear(texto):
    """Devuelve (redes, errores)."""
    redes, errores = [], []
    for t in entradas(texto):
        try:
            redes.append(ipaddress.ip_network(t, strict=False))
        except ValueError:
            errores.append(t)
    return redes, errores


def permitida(ip_texto, redes):
    if not redes:
        return True
    try:
        ip = ipaddress.ip_address(ip_texto)
    except ValueError:
        return False
    if any(ip in red for red in LOOPBACK):
        return True
    return any(ip in red for red in redes)
