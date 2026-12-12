"""Utilidades compartidas por las vistas."""
from functools import wraps

from flask import abort, flash, g, request


def roles(*permitidos):
    """Restringe una vista a ciertos roles. 'admin' siempre tiene acceso."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if g.user is None or (g.user["rol"] != "admin" and g.user["rol"] not in permitidos):
                abort(403, "No tienes permiso para esta sección.")
            return fn(*args, **kwargs)
        return wrapper
    return deco


def form_str(nombre, default=""):
    return (request.form.get(nombre) or default).strip()


def form_num(nombre, default=0.0):
    txt = (request.form.get(nombre) or "").replace(",", "").replace("Q", "").strip()
    if not txt:
        return default
    try:
        return float(txt)
    except ValueError:
        return default


def form_int(nombre, default=None):
    try:
        return int(request.form.get(nombre, ""))
    except (TypeError, ValueError):
        return default


def requerido(**campos):
    """Devuelve True si todos los campos tienen valor; si no, muestra un aviso."""
    faltan = [etiqueta for etiqueta, valor in campos.items() if valor in (None, "")]
    if faltan:
        flash("Falta completar: " + ", ".join(f.replace("_", " ") for f in faltan), "error")
        return False
    return True


def obtener_o_404(db, sql, params):
    fila = db.execute(sql, params).fetchone()
    if fila is None:
        abort(404, "No se encontró el registro.")
    return fila
