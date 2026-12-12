"""MilesDental: software de gestión para clínicas dentales, 100% local."""
import os
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Flask, abort, g, redirect, request, session, url_for

from . import db as dbmod

__version__ = "1.0.0"

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def _secret_key(data_dir: Path) -> str:
    f = data_dir / "clave_secreta.txt"
    if f.exists():
        return f.read_text().strip()
    key = secrets.token_hex(32)
    f.write_text(key)
    return key


def create_app(test_config=None):
    app = Flask(__name__)
    base = Path(os.environ.get("DENTALOCAL_DATOS", Path(__file__).resolve().parent.parent / "datos"))
    if test_config and "DATA_DIR" in test_config:
        base = Path(test_config["DATA_DIR"])
    base.mkdir(parents=True, exist_ok=True)

    app.config.update(
        DATA_DIR=str(base),
        DATABASE=str(base / "dentalocal.db"),
        BACKUP_DIR=str(base / "respaldos"),
        SECRET_KEY=_secret_key(base),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=50 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)

    dbmod.init_db(app)
    app.teardown_appcontext(dbmod.close_db)

    # ---------- seguridad: sesión + CSRF ----------
    @app.before_request
    def control_de_acceso():
        from .acceso import CLAVE, parsear, permitida
        fila = dbmod.get_db().execute("SELECT valor FROM config WHERE clave = ?", (CLAVE,)).fetchone()
        redes, _ = parsear(fila["valor"] if fila else "")
        if not permitida(request.remote_addr, redes):
            abort(403, "Este equipo no tiene permiso para abrir MilesDental. "
                       "Pide al administrador que lo agregue en Configuración → Acceso.")

    @app.before_request
    def cargar_usuario():
        g.user = None
        uid = session.get("uid")
        if uid:
            g.user = dbmod.get_db().execute(
                "SELECT * FROM usuarios WHERE id = ? AND activo = 1", (uid,)
            ).fetchone()
            if g.user is None:
                session.clear()

    @app.before_request
    def proteger_csrf():
        if request.method == "POST" and not app.config.get("TESTING_NO_CSRF"):
            token = request.form.get("_csrf") or request.headers.get("X-CSRF-Token")
            if not token or token != session.get("_csrf"):
                abort(400, "Formulario vencido. Recarga la página e intenta de nuevo.")

    @app.before_request
    def exigir_login():
        abiertos = {"auth.login", "auth.setup", "static"}
        if request.endpoint in abiertos or request.endpoint is None:
            return None
        hay_usuarios = dbmod.get_db().execute("SELECT 1 FROM usuarios LIMIT 1").fetchone()
        if not hay_usuarios:
            return redirect(url_for("auth.setup"))
        if g.user is None:
            return redirect(url_for("auth.login", next=request.full_path))
        return None

    def csrf_token():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(16)
        return session["_csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token  # visible también dentro de macros

    @app.context_processor
    def inyectar():
        return {
            "cfg": dbmod.get_config(),
            "hoy": date.today(),
            "version": __version__,
        }

    # ---------- filtros de plantilla ----------
    @app.template_filter("q")
    def fmt_moneda(valor):
        try:
            v = float(valor or 0)
        except (TypeError, ValueError):
            v = 0.0
        signo = "-" if v < 0 else ""
        return f"{signo}Q {abs(v):,.2f}"

    @app.template_filter("fecha")
    def fmt_fecha(valor):
        if not valor:
            return ""
        d = _a_fecha(valor)
        return d.strftime("%d/%m/%Y") if d else valor

    @app.template_filter("fecha_larga")
    def fmt_fecha_larga(valor):
        d = _a_fecha(valor)
        if not d:
            return valor or ""
        return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"

    @app.template_filter("hora")
    def fmt_hora(valor):
        return str(valor)[11:16] if valor and len(str(valor)) >= 16 else ""

    @app.template_filter("edad")
    def fmt_edad(valor):
        d = _a_fecha(valor)
        if not d:
            return ""
        hoy = date.today()
        return hoy.year - d.year - ((hoy.month, hoy.day) < (d.month, d.day))

    # ---------- blueprints ----------
    from .views import admin, agenda, auth, clinica, finanzas, inicio, inventario, pacientes, reportes

    for bp in (auth.bp, inicio.bp, pacientes.bp, agenda.bp, clinica.bp, finanzas.bp,
               inventario.bp, reportes.bp, admin.bp):
        app.register_blueprint(bp)

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def error(e):
        from flask import render_template
        return render_template("error.html", error=e), e.code

    if not app.config.get("TESTING"):
        try:
            dbmod.backup_diario(app)
        except Exception as exc:  # un fallo en el respaldo no debe impedir arrancar
            app.logger.warning("No se pudo hacer el respaldo automático: %s", exc)

    return app


def _a_fecha(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    try:
        return datetime.strptime(str(valor)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None
