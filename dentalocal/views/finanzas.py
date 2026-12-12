"""Presupuestos (planes de tratamiento), pagos, caja diaria y gastos."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..db import get_db
from ..servicios import estado_cuenta, pagado_presupuesto, total_presupuesto
from .util import form_int, form_num, form_str, obtener_o_404, requerido, roles

bp = Blueprint("finanzas", __name__, url_prefix="/finanzas")

ESTADOS_PRES = {"borrador": "Borrador", "aprobado": "Aprobado", "rechazado": "Rechazado",
                "completado": "Completado"}
METODOS = {"efectivo": "Efectivo", "tarjeta": "Tarjeta", "transferencia": "Transferencia",
           "cheque": "Cheque", "otro": "Otro"}
CATEGORIAS_GASTO = ["Materiales", "Laboratorio", "Alquiler", "Servicios (luz, agua, internet)",
                    "Salarios", "Mantenimiento de equipo", "Impuestos", "Publicidad", "Otros"]


# ---------------- presupuestos ----------------
@bp.route("/paciente/<int:pid>/presupuesto/nuevo", methods=["POST"])
def nuevo_presupuesto(pid):
    db = get_db()
    obtener_o_404(db, "SELECT id FROM pacientes WHERE id = ?", (pid,))
    doctor = g.user["id"] if g.user["rol"] in ("doctor", "admin") else None
    cur = db.execute("INSERT INTO presupuestos (paciente_id, doctor_id, fecha) VALUES (?,?,?)",
                     (pid, doctor, date.today().isoformat()))
    db.commit()
    return redirect(url_for("finanzas.presupuesto", prid=cur.lastrowid))


def _cargar_presupuesto(db, prid):
    pr = obtener_o_404(db, """SELECT pr.*, p.nombres, p.apellidos, p.telefono, p.dpi, u.nombre AS doctor
                              FROM presupuestos pr JOIN pacientes p ON p.id = pr.paciente_id
                              LEFT JOIN usuarios u ON u.id = pr.doctor_id WHERE pr.id = ?""", (prid,))
    items = db.execute("""SELECT i.*, (i.cantidad * i.precio_unitario - i.descuento) AS total
                          FROM presupuesto_items i WHERE i.presupuesto_id = ? ORDER BY i.id""",
                       (prid,)).fetchall()
    return pr, items


@bp.route("/presupuesto/<int:prid>", methods=["GET", "POST"])
def presupuesto(prid):
    db = get_db()
    pr, items = _cargar_presupuesto(db, prid)
    if request.method == "POST":
        accion = request.form.get("accion")
        if accion == "agregar":
            tid = form_int("tratamiento_id")
            trat = db.execute("SELECT * FROM tratamientos WHERE id = ?", (tid or 0,)).fetchone()
            descripcion = form_str("descripcion") or (trat["nombre"] if trat else "")
            precio = form_num("precio_unitario", trat["precio"] if trat else 0)
            cantidad = max(form_int("cantidad", 1) or 1, 1)
            descuento = max(form_num("descuento"), 0)
            if requerido(tratamiento=descripcion):
                if descuento > cantidad * precio:
                    flash("El descuento no puede ser mayor que el total de la línea.", "error")
                else:
                    db.execute("""INSERT INTO presupuesto_items (presupuesto_id, tratamiento_id, descripcion,
                                  diente, cantidad, precio_unitario, descuento) VALUES (?,?,?,?,?,?,?)""",
                               (prid, trat["id"] if trat else None, descripcion, form_str("diente") or None,
                                cantidad, precio, descuento))
                    db.commit()
        elif accion == "quitar":
            db.execute("DELETE FROM presupuesto_items WHERE id = ? AND presupuesto_id = ?",
                       (form_int("item_id"), prid))
            db.commit()
        elif accion == "realizado":
            item_id = form_int("item_id")
            db.execute("""UPDATE presupuesto_items
                          SET realizado = 1 - realizado,
                              realizado_en = CASE WHEN realizado = 0 THEN date('now', 'localtime') END
                          WHERE id = ? AND presupuesto_id = ?""", (item_id, prid))
            # si todos quedaron realizados y estaba aprobado, se completa
            pend = db.execute("SELECT COUNT(*) FROM presupuesto_items WHERE presupuesto_id=? AND realizado=0",
                              (prid,)).fetchone()[0]
            if pend == 0 and pr["estado"] == "aprobado":
                db.execute("UPDATE presupuestos SET estado = 'completado' WHERE id = ?", (prid,))
                flash("Todos los tratamientos están realizados: el presupuesto pasó a «Completado».", "ok")
            elif pend > 0 and pr["estado"] == "completado":
                db.execute("UPDATE presupuestos SET estado = 'aprobado' WHERE id = ?", (prid,))
            db.commit()
        elif accion == "estado":
            estado = form_str("estado")
            if estado in ESTADOS_PRES:
                if estado in ("aprobado", "completado") and not items:
                    flash("Agrega al menos un tratamiento antes de aprobar.", "error")
                else:
                    db.execute("UPDATE presupuestos SET estado = ? WHERE id = ?", (estado, prid))
                    db.commit()
                    flash(f"Presupuesto marcado como «{ESTADOS_PRES[estado]}».", "ok")
        elif accion == "notas":
            db.execute("UPDATE presupuestos SET notas = ? WHERE id = ?", (form_str("notas"), prid))
            db.commit()
            flash("Notas guardadas.", "ok")
        return redirect(url_for("finanzas.presupuesto", prid=prid))

    tratamientos = db.execute("SELECT * FROM tratamientos WHERE activo = 1 ORDER BY nombre").fetchall()
    pagos = db.execute("SELECT * FROM pagos WHERE presupuesto_id = ? ORDER BY fecha DESC, id DESC",
                       (prid,)).fetchall()
    total, pagado = total_presupuesto(db, prid), pagado_presupuesto(db, prid)
    return render_template("finanzas/presupuesto.html", pr=pr, items=items, tratamientos=tratamientos,
                           total=total, pagado=pagado, pagos=pagos, ESTADOS=ESTADOS_PRES, METODOS=METODOS)


@bp.route("/presupuesto/<int:prid>/eliminar", methods=["POST"])
@roles("doctor")
def eliminar_presupuesto(prid):
    db = get_db()
    pr = obtener_o_404(db, "SELECT * FROM presupuestos WHERE id = ?", (prid,))
    if pagado_presupuesto(db, prid) > 0:
        flash("No se puede eliminar: tiene pagos registrados. Márcalo como «Rechazado» o anula los pagos.", "error")
        return redirect(url_for("finanzas.presupuesto", prid=prid))
    db.execute("DELETE FROM presupuestos WHERE id = ?", (prid,))
    db.commit()
    flash("Presupuesto eliminado.", "ok")
    return redirect(url_for("pacientes.ficha", pid=pr["paciente_id"], tab="presupuestos"))


@bp.route("/presupuesto/<int:prid>/imprimir")
def imprimir_presupuesto(prid):
    db = get_db()
    pr, items = _cargar_presupuesto(db, prid)
    return render_template("finanzas/presupuesto_imprimir.html", pr=pr, items=items,
                           total=total_presupuesto(db, prid), pagado=pagado_presupuesto(db, prid),
                           ESTADOS=ESTADOS_PRES)


# ---------------- pagos ----------------
@bp.route("/paciente/<int:pid>/pago", methods=["GET", "POST"])
def nuevo_pago(pid):
    db = get_db()
    p = obtener_o_404(db, "SELECT * FROM pacientes WHERE id = ?", (pid,))
    presupuestos = db.execute(
        """SELECT pr.id, pr.fecha, pr.estado FROM presupuestos pr
           WHERE pr.paciente_id = ? AND pr.estado IN ('aprobado', 'completado') ORDER BY pr.fecha DESC""",
        (pid,)).fetchall()
    pres_info = [{"id": x["id"], "fecha": x["fecha"],
                  "saldo": round(total_presupuesto(db, x["id"]) - pagado_presupuesto(db, x["id"]), 2)}
                 for x in presupuestos]
    if request.method == "POST":
        monto = form_num("monto")
        metodo = form_str("metodo", "efectivo")
        fecha = form_str("fecha", date.today().isoformat())
        presupuesto_id = form_int("presupuesto_id")
        if presupuesto_id and presupuesto_id not in {x["id"] for x in presupuestos}:
            abort(400)
        if metodo not in METODOS:
            abort(400)
        if monto <= 0:
            flash("El monto debe ser mayor que cero.", "error")
        else:
            cur = db.execute("""INSERT INTO pagos (paciente_id, presupuesto_id, fecha, monto, metodo,
                                referencia, notas, usuario_id) VALUES (?,?,?,?,?,?,?,?)""",
                             (pid, presupuesto_id, fecha, monto, metodo, form_str("referencia") or None,
                              form_str("notas") or None, g.user["id"]))
            db.commit()
            flash("Pago registrado.", "ok")
            if request.form.get("imprimir"):
                return redirect(url_for("finanzas.recibo", pago_id=cur.lastrowid))
            return redirect(url_for("pacientes.ficha", pid=pid, tab="pagos"))
    return render_template("finanzas/pago_form.html", p=p, presupuestos=pres_info, METODOS=METODOS,
                           cuenta=estado_cuenta(db, pid),
                           pre_sel=request.args.get("presupuesto", type=int))


@bp.route("/pago/<int:pago_id>/anular", methods=["POST"])
@roles()
def anular_pago(pago_id):
    db = get_db()
    pago = obtener_o_404(db, "SELECT * FROM pagos WHERE id = ?", (pago_id,))
    motivo = form_str("motivo")
    nota = ((pago["notas"] or "") + f" [ANULADO: {motivo or 'sin motivo'} — {g.user['nombre']}]").strip()
    db.execute("UPDATE pagos SET anulado = 1, notas = ? WHERE id = ?", (nota, pago_id))
    db.commit()
    flash("Pago anulado.", "ok")
    return redirect(url_for("pacientes.ficha", pid=pago["paciente_id"], tab="pagos"))


@bp.route("/pago/<int:pago_id>/recibo")
def recibo(pago_id):
    db = get_db()
    pago = obtener_o_404(db, """SELECT pg.*, p.nombres, p.apellidos, p.dpi, u.nombre AS usuario
                                FROM pagos pg JOIN pacientes p ON p.id = pg.paciente_id
                                LEFT JOIN usuarios u ON u.id = pg.usuario_id WHERE pg.id = ?""", (pago_id,))
    return render_template("finanzas/recibo.html", pago=pago, cuenta=estado_cuenta(db, pago["paciente_id"]),
                           METODOS=METODOS)


# ---------------- caja y gastos ----------------
@bp.route("/caja")
@roles("recepcion", "asistente")
def caja():
    db = get_db()
    fecha = request.args.get("fecha") or date.today().isoformat()
    pagos = db.execute("""SELECT pg.*, p.nombres, p.apellidos, u.nombre AS usuario
                          FROM pagos pg JOIN pacientes p ON p.id = pg.paciente_id
                          LEFT JOIN usuarios u ON u.id = pg.usuario_id
                          WHERE pg.fecha = ? ORDER BY pg.id""", (fecha,)).fetchall()
    gastos = db.execute("SELECT * FROM gastos WHERE fecha = ? ORDER BY id", (fecha,)).fetchall()
    por_metodo = {}
    for pg in pagos:
        if not pg["anulado"]:
            por_metodo[pg["metodo"]] = por_metodo.get(pg["metodo"], 0) + pg["monto"]
    total_ing = sum(por_metodo.values())
    total_gas = sum(gx["monto"] for gx in gastos)
    return render_template("finanzas/caja.html", fecha=fecha, pagos=pagos, gastos=gastos,
                           por_metodo=por_metodo, total_ing=total_ing, total_gas=total_gas,
                           METODOS=METODOS, CATEGORIAS=CATEGORIAS_GASTO)


@bp.route("/gasto", methods=["POST"])
@roles("recepcion", "asistente")
def nuevo_gasto():
    db = get_db()
    fecha = form_str("fecha", date.today().isoformat())
    categoria, monto = form_str("categoria"), form_num("monto")
    if monto <= 0:
        flash("El monto del gasto debe ser mayor que cero.", "error")
    elif requerido(categoria=categoria):
        db.execute("INSERT INTO gastos (fecha, categoria, descripcion, monto, usuario_id) VALUES (?,?,?,?,?)",
                   (fecha, categoria, form_str("descripcion") or None, monto, g.user["id"]))
        db.commit()
        flash("Gasto registrado.", "ok")
    return redirect(url_for("finanzas.caja", fecha=fecha))


@bp.route("/gasto/<int:gid>/eliminar", methods=["POST"])
@roles()
def eliminar_gasto(gid):
    db = get_db()
    gx = obtener_o_404(db, "SELECT fecha FROM gastos WHERE id = ?", (gid,))
    db.execute("DELETE FROM gastos WHERE id = ?", (gid,))
    db.commit()
    flash("Gasto eliminado.", "ok")
    return redirect(url_for("finanzas.caja", fecha=gx["fecha"]))
