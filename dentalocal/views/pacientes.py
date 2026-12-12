"""Pacientes: listado, búsqueda, alta/edición y ficha con pestañas."""
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from ..db import get_db, normalizar
from ..servicios import ITEM_TOTAL, estado_cuenta
from .util import form_str, obtener_o_404, requerido, roles

bp = Blueprint("pacientes", __name__, url_prefix="/pacientes")

CAMPOS = ["nombres", "apellidos", "dpi", "fecha_nacimiento", "sexo", "telefono", "email",
          "direccion", "ocupacion", "contacto_emergencia", "alergias", "antecedentes",
          "medicamentos", "notas"]


def _buscar(db, q, limite=200):
    sql = "SELECT * FROM pacientes WHERE activo = 1"
    params = []
    for palabra in normalizar(q).split():
        sql += " AND (norm(nombres) LIKE ? OR norm(apellidos) LIKE ? OR dpi LIKE ? OR telefono LIKE ?)"
        params += [f"%{palabra}%"] * 4
    sql += " ORDER BY apellidos, nombres LIMIT ?"
    params.append(limite)
    return db.execute(sql, params).fetchall()


@bp.route("/")
def lista():
    q = request.args.get("q", "").strip()
    pacientes = _buscar(get_db(), q)
    return render_template("pacientes/lista.html", pacientes=pacientes, q=q)


@bp.route("/buscar.json")
def buscar_json():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify([])
    filas = _buscar(get_db(), q, limite=15)
    return jsonify([{"id": p["id"], "nombre": f"{p['nombres']} {p['apellidos']}",
                     "telefono": p["telefono"] or ""} for p in filas])


@bp.route("/nuevo", methods=["GET", "POST"])
@bp.route("/<int:pid>/editar", methods=["GET", "POST"])
def form(pid=None):
    db = get_db()
    paciente = obtener_o_404(db, "SELECT * FROM pacientes WHERE id = ?", (pid,)) if pid else None
    if request.method == "POST":
        datos = {c: form_str(c) or None for c in CAMPOS}
        if requerido(nombres=datos["nombres"], apellidos=datos["apellidos"]):
            if paciente:
                sets = ", ".join(f"{c} = ?" for c in CAMPOS)
                db.execute(f"UPDATE pacientes SET {sets} WHERE id = ?", [datos[c] for c in CAMPOS] + [pid])
            else:
                cols = ", ".join(CAMPOS)
                marks = ", ".join("?" for _ in CAMPOS)
                cur = db.execute(f"INSERT INTO pacientes ({cols}) VALUES ({marks})", [datos[c] for c in CAMPOS])
                pid = cur.lastrowid
            db.commit()
            flash("Paciente guardado.", "ok")
            return redirect(url_for("pacientes.ficha", pid=pid))
        paciente = datos  # devolver lo escrito para no perderlo
    return render_template("pacientes/form.html", p=paciente, editando=pid is not None, pid=pid)


@bp.route("/<int:pid>/archivar", methods=["POST"])
@roles()
def archivar(pid):
    db = get_db()
    db.execute("UPDATE pacientes SET activo = 0 WHERE id = ?", (pid,))
    db.commit()
    flash("Paciente archivado. Sus datos se conservan.", "ok")
    return redirect(url_for("pacientes.lista"))


@bp.route("/<int:pid>")
def ficha(pid):
    db = get_db()
    p = obtener_o_404(db, "SELECT * FROM pacientes WHERE id = ?", (pid,))
    tab = request.args.get("tab", "resumen")
    ctx = {"p": p, "tab": tab, "cuenta": estado_cuenta(db, pid)}

    ctx["proximas"] = db.execute(
        """SELECT c.*, u.nombre AS doctor FROM citas c JOIN usuarios u ON u.id = c.doctor_id
           WHERE c.paciente_id = ? AND c.inicio >= datetime('now', 'localtime', 'start of day')
           AND c.estado != 'cancelada' ORDER BY c.inicio LIMIT 5""", (pid,)).fetchall()

    if tab in ("resumen", "citas"):
        ctx["citas"] = db.execute(
            """SELECT c.*, u.nombre AS doctor FROM citas c JOIN usuarios u ON u.id = c.doctor_id
               WHERE c.paciente_id = ? ORDER BY c.inicio DESC""", (pid,)).fetchall()
    if tab in ("resumen", "evolucion"):
        ctx["evoluciones"] = db.execute(
            """SELECT e.*, u.nombre AS doctor FROM evoluciones e LEFT JOIN usuarios u ON u.id = e.doctor_id
               WHERE e.paciente_id = ? ORDER BY e.fecha DESC, e.id DESC""", (pid,)).fetchall()
        ctx["doctores"] = db.execute(
            "SELECT id, nombre FROM usuarios WHERE activo = 1 AND rol IN ('doctor', 'admin') ORDER BY nombre"
        ).fetchall()
    if tab == "odontograma":
        filas = db.execute("SELECT diente, cara, estado, notas FROM odontograma WHERE paciente_id = ?",
                           (pid,)).fetchall()
        ctx["odonto"] = [dict(f) for f in filas]
    if tab in ("presupuestos", "pagos"):
        ctx["presupuestos"] = db.execute(
            f"""SELECT pr.*, u.nombre AS doctor,
                   (SELECT COALESCE(SUM({ITEM_TOTAL}), 0) FROM presupuesto_items i WHERE i.presupuesto_id = pr.id) AS total,
                   (SELECT COALESCE(SUM(monto), 0) FROM pagos pg WHERE pg.presupuesto_id = pr.id AND pg.anulado = 0) AS pagado
                FROM presupuestos pr LEFT JOIN usuarios u ON u.id = pr.doctor_id
                WHERE pr.paciente_id = ? ORDER BY pr.fecha DESC, pr.id DESC""", (pid,)).fetchall()
    if tab == "pagos":
        ctx["pagos"] = db.execute(
            """SELECT pg.*, u.nombre AS usuario FROM pagos pg LEFT JOIN usuarios u ON u.id = pg.usuario_id
               WHERE pg.paciente_id = ? ORDER BY pg.fecha DESC, pg.id DESC""", (pid,)).fetchall()
    return render_template("pacientes/ficha.html", **ctx)
