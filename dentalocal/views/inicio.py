"""Panel principal."""
from datetime import date

from flask import Blueprint, g, render_template

from ..db import get_db
from ..servicios import pacientes_con_saldo

bp = Blueprint("inicio", __name__)


@bp.route("/")
def index():
    db = get_db()
    hoy = date.today().isoformat()
    filtro_doc = ""
    params = [hoy + "%"]
    if g.user["rol"] == "doctor":
        filtro_doc = " AND c.doctor_id = ?"
        params.append(g.user["id"])
    citas = db.execute(
        f"""SELECT c.*, p.nombres, p.apellidos, p.telefono, u.nombre AS doctor, u.color
            FROM citas c JOIN pacientes p ON p.id = c.paciente_id JOIN usuarios u ON u.id = c.doctor_id
            WHERE c.inicio LIKE ? AND c.estado != 'cancelada' {filtro_doc}
            ORDER BY c.inicio""",
        params,
    ).fetchall()
    ingresos_hoy = db.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE fecha = ? AND anulado = 0", (hoy,)
    ).fetchone()[0]
    ingresos_mes = db.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE substr(fecha, 1, 7) = ? AND anulado = 0",
        (hoy[:7],),
    ).fetchone()[0]
    pacientes_total = db.execute("SELECT COUNT(*) FROM pacientes WHERE activo = 1").fetchone()[0]
    bajo_stock = db.execute(
        "SELECT * FROM inventario WHERE activo = 1 AND stock <= stock_minimo ORDER BY nombre"
    ).fetchall()
    saldos = pacientes_con_saldo(db, limite=5)
    return render_template(
        "inicio.html", citas=citas, ingresos_hoy=ingresos_hoy, ingresos_mes=ingresos_mes,
        pacientes_total=pacientes_total, bajo_stock=bajo_stock, saldos=saldos,
    )
