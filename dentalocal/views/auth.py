"""Inicio de sesión y configuración inicial."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import get_db
from .util import form_str, requerido

bp = Blueprint("auth", __name__)


@bp.route("/setup", methods=["GET", "POST"])
def setup():
    db = get_db()
    if db.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone():
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        nombre, usuario = form_str("nombre"), form_str("usuario").lower()
        clave, clave2 = request.form.get("clave", ""), request.form.get("clave2", "")
        clinica = form_str("clinica")
        if requerido(nombre=nombre, usuario=usuario, contraseña=clave):
            if len(clave) < 6:
                flash("La contraseña debe tener al menos 6 caracteres.", "error")
            elif clave != clave2:
                flash("Las contraseñas no coinciden.", "error")
            else:
                db.execute(
                    "INSERT INTO usuarios (nombre, usuario, password_hash, rol) VALUES (?, ?, ?, 'admin')",
                    (nombre, usuario, generate_password_hash(clave)),
                )
                if clinica:
                    db.execute("UPDATE config SET valor = ? WHERE clave = 'clinica_nombre'", (clinica,))
                db.commit()
                flash("¡Listo! Ya puedes iniciar sesión.", "ok")
                return redirect(url_for("auth.login"))
    return render_template("auth/setup.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("inicio.index"))
    if request.method == "POST":
        usuario = form_str("usuario").lower()
        clave = request.form.get("clave", "")
        user = get_db().execute(
            "SELECT * FROM usuarios WHERE usuario = ? AND activo = 1", (usuario,)
        ).fetchone()
        if user and check_password_hash(user["password_hash"], clave):
            csrf = session.get("_csrf")
            session.clear()
            session.permanent = True
            session["uid"] = user["id"]
            if csrf:
                session["_csrf"] = csrf
            destino = request.args.get("next") or ""
            if not destino.startswith("/") or destino.startswith("//"):
                destino = url_for("inicio.index")
            return redirect(destino)
        flash("Usuario o contraseña incorrectos.", "error")
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/mi-clave", methods=["GET", "POST"])
def mi_clave():
    if request.method == "POST":
        actual = request.form.get("actual", "")
        nueva, nueva2 = request.form.get("nueva", ""), request.form.get("nueva2", "")
        if not check_password_hash(g.user["password_hash"], actual):
            flash("La contraseña actual no es correcta.", "error")
        elif len(nueva) < 6:
            flash("La nueva contraseña debe tener al menos 6 caracteres.", "error")
        elif nueva != nueva2:
            flash("Las contraseñas nuevas no coinciden.", "error")
        else:
            db = get_db()
            db.execute("UPDATE usuarios SET password_hash = ? WHERE id = ?",
                       (generate_password_hash(nueva), g.user["id"]))
            db.commit()
            flash("Contraseña actualizada.", "ok")
            return redirect(url_for("inicio.index"))
    return render_template("auth/mi_clave.html")
