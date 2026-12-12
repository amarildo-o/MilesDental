"""Reportes: ingresos, gastos, tratamientos, citas, saldos pendientes. Exportación a CSV."""
import csv
import io
from datetime import date

from flask import Blueprint, Response, render_template, request

from ..db import get_db
from ..servicios import ITEM_TOTAL, pacientes_con_saldo
from .util import roles

bp = Blueprint("reportes", __name__, url_prefix="/reportes")


def _rango():
    hoy = date.today()
    desde = request.args.get("desde") or hoy.replace(day=1).isoformat()
    hasta = request.args.get("hasta") or hoy.isoformat()
    return desde, hasta


@bp.route("/")
@roles()
def index():
    db = get_db()
    desde, hasta = _rango()
    r = (desde, hasta)

    ingresos = db.execute("SELECT COALESCE(SUM(monto),0) FROM pagos WHERE anulado=0 AND fecha BETWEEN ? AND ?", r).fetchone()[0]
    gastos = db.execute("SELECT COALESCE(SUM(monto),0) FROM gastos WHERE fecha BETWEEN ? AND ?", r).fetchone()[0]
    por_metodo = db.execute("""SELECT metodo, SUM(monto) AS total, COUNT(*) AS n FROM pagos
                               WHERE anulado=0 AND fecha BETWEEN ? AND ? GROUP BY metodo ORDER BY total DESC""", r).fetchall()
    por_mes = db.execute("""SELECT substr(fecha,1,7) AS mes, SUM(monto) AS total FROM pagos
                            WHERE anulado=0 AND fecha BETWEEN ? AND ? GROUP BY mes ORDER BY mes""", r).fetchall()
    gastos_cat = db.execute("""SELECT categoria, SUM(monto) AS total FROM gastos WHERE fecha BETWEEN ? AND ?
                               GROUP BY categoria ORDER BY total DESC""", r).fetchall()
    tratamientos = db.execute(f"""SELECT i.descripcion, COUNT(*) AS n, SUM({ITEM_TOTAL}) AS total
                                  FROM presupuesto_items i WHERE i.realizado = 1 AND i.realizado_en BETWEEN ? AND ?
                                  GROUP BY i.descripcion ORDER BY n DESC LIMIT 15""", r).fetchall()
    por_doctor = db.execute(f"""SELECT COALESCE(u.nombre, 'Sin asignar') AS doctor, COUNT(*) AS n, SUM({ITEM_TOTAL}) AS total
                                FROM presupuesto_items i JOIN presupuestos p ON p.id = i.presupuesto_id
                                LEFT JOIN usuarios u ON u.id = p.doctor_id
                                WHERE i.realizado = 1 AND i.realizado_en BETWEEN ? AND ?
                                GROUP BY doctor ORDER BY total DESC""", r).fetchall()
    citas = db.execute("""SELECT estado, COUNT(*) AS n FROM citas WHERE substr(inicio,1,10) BETWEEN ? AND ?
                          GROUP BY estado""", r).fetchall()
    nuevos = db.execute("SELECT COUNT(*) FROM pacientes WHERE substr(creado_en,1,10) BETWEEN ? AND ?", r).fetchone()[0]
    saldos = pacientes_con_saldo(db)
    max_mes = max([m["total"] for m in por_mes] or [1])
    return render_template("reportes/index.html", desde=desde, hasta=hasta, ingresos=ingresos, gastos=gastos,
                           por_metodo=por_metodo, por_mes=por_mes, max_mes=max_mes, gastos_cat=gastos_cat,
                           tratamientos=tratamientos, por_doctor=por_doctor, citas={c["estado"]: c["n"] for c in citas},
                           nuevos=nuevos, saldos=saldos, total_saldos=sum(s["saldo"] for s in saldos))


@bp.route("/exportar/<que>.csv")
@roles()
def exportar(que):
    db = get_db()
    desde, hasta = _rango()
    if que == "pagos":
        enc = ["Fecha", "Paciente", "Monto", "Método", "Referencia", "Anulado", "Registrado por"]
        filas = db.execute("""SELECT pg.fecha, p.nombres || ' ' || p.apellidos, pg.monto, pg.metodo, pg.referencia,
                              CASE pg.anulado WHEN 1 THEN 'Sí' ELSE 'No' END, u.nombre
                              FROM pagos pg JOIN pacientes p ON p.id = pg.paciente_id
                              LEFT JOIN usuarios u ON u.id = pg.usuario_id
                              WHERE pg.fecha BETWEEN ? AND ? ORDER BY pg.fecha""", (desde, hasta)).fetchall()
    elif que == "gastos":
        enc = ["Fecha", "Categoría", "Descripción", "Monto"]
        filas = db.execute("SELECT fecha, categoria, descripcion, monto FROM gastos WHERE fecha BETWEEN ? AND ? ORDER BY fecha",
                           (desde, hasta)).fetchall()
    elif que == "pacientes":
        enc = ["ID", "Nombres", "Apellidos", "DPI", "Nacimiento", "Teléfono", "Email", "Dirección", "Registrado"]
        filas = db.execute("""SELECT id, nombres, apellidos, dpi, fecha_nacimiento, telefono, email, direccion, creado_en
                              FROM pacientes WHERE activo = 1 ORDER BY apellidos""").fetchall()
    elif que == "saldos":
        enc = ["ID", "Nombres", "Apellidos", "Teléfono", "Cargos", "Pagos", "Saldo"]
        filas = [(s["id"], s["nombres"], s["apellidos"], s["telefono"], s["cargos"], s["pagos"], s["saldo"])
                 for s in pacientes_con_saldo(db)]
    else:
        return Response("Reporte no encontrado", status=404)
    buf = io.StringIO()
    buf.write("﻿")  # BOM para que Excel abra bien las tildes
    w = csv.writer(buf)
    w.writerow(enc)
    for f in filas:
        w.writerow(list(f))
    nombre = f"{que}_{desde}_{hasta}.csv" if que in ("pagos", "gastos") else f"{que}.csv"
    return Response(buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={nombre}"})
