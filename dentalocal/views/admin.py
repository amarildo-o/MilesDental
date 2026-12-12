"""Administración: usuarios, datos de la clínica, catálogo de tratamientos y respaldos."""
from pathlib import Path

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template, request,
                   send_file, url_for)
from werkzeug.security import generate_password_hash

from ..db import backup_db, get_db
from .util import form_int, form_num, form_str, obtener_o_404, requerido, roles

bp = Blueprint("admin", __name__, url_prefix="/admin")

ROLES = {"admin": "Administrador", "doctor": "Doctor(a)", "recepcion": "Recepción",
         "asistente": "Asistente"}


@bp.route("/")
@roles()
def index():
    return redirect(url_for("admin.usuarios"))


# ---------------- usuarios ----------------
@bp.route("/usuarios")
@roles()
def usuarios():
    filas = get_db().execute("SELECT * FROM usuarios ORDER BY activo DESC, nombre").fetchall()
    return render_template("admin/usuarios.html", usuarios=filas, ROLES=ROLES)


@bp.route("/usuarios/nuevo", methods=["GET", "POST"])
@bp.route("/usuarios/<int:uid>", methods=["GET", "POST"])
@roles()
def usuario_form(uid=None):
    db = get_db()
    user = obtener_o_404(db, "SELECT * FROM usuarios WHERE id = ?", (uid,)) if uid else None
    if request.method == "POST":
        nombre, usuario = form_str("nombre"), form_str("usuario").lower()
        rol, color = form_str("rol"), form_str("color", "#2f7d6d")
        clave = request.form.get("clave", "")
        activo = 1 if request.form.get("activo") else 0
        if rol not in ROLES:
            abort(400)
        if user and user["id"] == g.user["id"] and (rol != "admin" or not activo):
            flash("No puedes quitarte tu propio acceso de administrador.", "error")
        elif requerido(nombre=nombre, usuario=usuario):
            existe = db.execute("SELECT id FROM usuarios WHERE usuario = ? AND id != ?",
                                (usuario, uid or 0)).fetchone()
            if existe:
                flash("Ese nombre de usuario ya existe.", "error")
            elif not user and len(clave) < 6:
                flash("La contraseña debe tener al menos 6 caracteres.", "error")
            elif user and clave and len(clave) < 6:
                flash("La contraseña debe tener al menos 6 caracteres.", "error")
            else:
                if user:
                    db.execute("UPDATE usuarios SET nombre=?, usuario=?, rol=?, color=?, activo=? WHERE id=?",
                               (nombre, usuario, rol, color, activo, uid))
                    if clave:
                        db.execute("UPDATE usuarios SET password_hash=? WHERE id=?",
                                   (generate_password_hash(clave), uid))
                else:
                    db.execute("INSERT INTO usuarios (nombre, usuario, password_hash, rol, color) VALUES (?,?,?,?,?)",
                               (nombre, usuario, generate_password_hash(clave), rol, color))
                db.commit()
                flash("Usuario guardado.", "ok")
                return redirect(url_for("admin.usuarios"))
    return render_template("admin/usuario_form.html", u=user, ROLES=ROLES)


def _usuario_tiene_registros(db, uid):
    """True si alguna tabla apunta al usuario mediante una clave foránea."""
    for tabla in [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]:
        for fk in db.execute(f"PRAGMA foreign_key_list({tabla})").fetchall():
            if fk["table"] == "usuarios" and db.execute(
                    f"SELECT 1 FROM {tabla} WHERE {fk['from']} = ? LIMIT 1", (uid,)).fetchone():
                return True
    return False


@bp.route("/usuarios/<int:uid>/eliminar", methods=["POST"])
@roles()
def usuario_eliminar(uid):
    db = get_db()
    obtener_o_404(db, "SELECT id FROM usuarios WHERE id = ?", (uid,))
    if uid == g.user["id"]:
        flash("No puedes eliminar tu propio usuario.", "error")
    elif _usuario_tiene_registros(db, uid):
        flash("No se puede eliminar: tiene citas, pagos u otros registros. Desactívalo en su lugar.", "error")
    else:
        db.execute("DELETE FROM usuarios WHERE id = ?", (uid,))
        db.commit()
        flash("Usuario eliminado.", "ok")
        return redirect(url_for("admin.usuarios"))
    return redirect(url_for("admin.usuario_form", uid=uid))


# ---------------- datos de la clínica ----------------
@bp.route("/clinica", methods=["GET", "POST"])
@roles()
def clinica():
    db = get_db()
    if request.method == "POST":
        for clave in ("clinica_nombre", "clinica_direccion", "clinica_telefono", "clinica_nit",
                      "agenda_inicio", "agenda_fin", "agenda_intervalo"):
            db.execute("UPDATE config SET valor = ? WHERE clave = ?", (form_str(clave), clave))
        db.commit()
        flash("Configuración guardada.", "ok")
        return redirect(url_for("admin.clinica"))
    return render_template("admin/clinica.html")


# ---------------- acceso por IP ----------------
@bp.route("/acceso", methods=["GET", "POST"])
@roles()
def acceso():
    from ..acceso import CLAVE, entradas, parsear, permitida
    db = get_db()
    ip_actual = request.remote_addr
    if request.method == "POST":
        texto = request.form.get("ips", "")
        redes, errores = parsear(texto)
        if errores:
            flash("Estas entradas no son una IP o rango válido: " + ", ".join(errores), "error")
        elif redes and not permitida(ip_actual, redes):
            flash(f"La lista no incluye tu IP actual ({ip_actual}). Agrégala o te quedarías sin acceso.", "error")
        else:
            db.execute("UPDATE config SET valor = ? WHERE clave = ?", ("\n".join(entradas(texto)), CLAVE))
            db.commit()
            flash("Lista de acceso guardada.", "ok")
            return redirect(url_for("admin.acceso"))
        valor = texto
    else:
        fila = db.execute("SELECT valor FROM config WHERE clave = ?", (CLAVE,)).fetchone()
        valor = fila["valor"] if fila else ""
    return render_template("admin/acceso.html", valor=valor, ip_actual=ip_actual,
                           sin_restriccion=not entradas(valor))


# ---------------- catálogo de tratamientos ----------------
@bp.route("/tratamientos", methods=["GET", "POST"])
@roles("doctor")
def tratamientos():
    db = get_db()
    if request.method == "POST":
        tid = form_int("id")
        nombre, precio = form_str("nombre"), form_num("precio")
        activo = 1 if request.form.get("activo", "1") == "1" else 0
        if requerido(nombre=nombre):
            if tid:
                db.execute("UPDATE tratamientos SET nombre=?, precio=?, activo=? WHERE id=?",
                           (nombre, precio, activo, tid))
            else:
                db.execute("INSERT INTO tratamientos (nombre, precio) VALUES (?, ?)", (nombre, precio))
            db.commit()
            flash("Tratamiento guardado.", "ok")
        return redirect(url_for("admin.tratamientos"))
    filas = db.execute("SELECT * FROM tratamientos ORDER BY activo DESC, nombre").fetchall()
    return render_template("admin/tratamientos.html", tratamientos=filas)


# ---------------- respaldos ----------------
@bp.route("/respaldos", methods=["GET", "POST"])
@roles()
def respaldos():
    carpeta = Path(current_app.config["BACKUP_DIR"])
    if request.method == "POST":
        destino = backup_db(current_app._get_current_object(), motivo="manual")
        flash(f"Respaldo creado: {destino.name}", "ok")
        return redirect(url_for("admin.respaldos"))
    archivos = []
    if carpeta.exists():
        for f in sorted(carpeta.glob("dentalocal_*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
            archivos.append({"nombre": f.name, "tam": f.stat().st_size / 1024})
    return render_template("admin/respaldos.html", archivos=archivos, carpeta=str(carpeta))


@bp.route("/respaldos/<nombre>")
@roles()
def descargar_respaldo(nombre):
    carpeta = Path(current_app.config["BACKUP_DIR"]).resolve()
    archivo = (carpeta / nombre).resolve()
    if archivo.parent != carpeta or not archivo.name.startswith("dentalocal_") or not archivo.exists():
        abort(404)
    return send_file(archivo, as_attachment=True)
