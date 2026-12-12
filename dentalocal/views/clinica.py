"""Ficha clínica: notas de evolución y odontograma."""
from datetime import date

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, url_for

from ..db import get_db
from .util import form_int, form_str, obtener_o_404, requerido, roles

bp = Blueprint("clinica", __name__, url_prefix="/clinica")

# Estados por cara del diente
ESTADOS_CARA = {"caries", "obturado", "sellante", "fractura"}
# Estados del diente completo
ESTADOS_DIENTE = {"ausente", "extraccion", "corona", "endodoncia", "implante"}
CARAS = {"O", "V", "L", "M", "D"}
DIENTES = ({c * 10 + n for c in (1, 2, 3, 4) for n in range(1, 9)}
           | {c * 10 + n for c in (5, 6, 7, 8) for n in range(1, 6)})


@bp.route("/<int:pid>/evolucion", methods=["POST"])
@bp.route("/<int:pid>/evolucion/<int:eid>", methods=["POST"])
@roles("doctor")
def guardar_evolucion(pid, eid=None):
    db = get_db()
    obtener_o_404(db, "SELECT id FROM pacientes WHERE id = ?", (pid,))
    fecha = form_str("fecha", date.today().isoformat())
    datos = (form_str("motivo"), form_str("diagnostico"), form_str("tratamiento"), form_str("indicaciones"))
    doctor_id = form_int("doctor_id") or g.user["id"]
    if not any(datos):
        flash("La nota está vacía.", "error")
    elif requerido(fecha=fecha):
        if eid:
            db.execute("""UPDATE evoluciones SET fecha=?, doctor_id=?, motivo=?, diagnostico=?, tratamiento=?,
                          indicaciones=? WHERE id=? AND paciente_id=?""",
                       (fecha, doctor_id, *datos, eid, pid))
        else:
            db.execute("""INSERT INTO evoluciones (paciente_id, doctor_id, fecha, motivo, diagnostico,
                          tratamiento, indicaciones) VALUES (?,?,?,?,?,?,?)""",
                       (pid, doctor_id, fecha, *datos))
        db.commit()
        flash("Nota clínica guardada.", "ok")
    return redirect(url_for("pacientes.ficha", pid=pid, tab="evolucion"))


@bp.route("/<int:pid>/evolucion/<int:eid>/eliminar", methods=["POST"])
@roles("doctor")
def eliminar_evolucion(pid, eid):
    db = get_db()
    db.execute("DELETE FROM evoluciones WHERE id = ? AND paciente_id = ?", (eid, pid))
    db.commit()
    flash("Nota eliminada.", "ok")
    return redirect(url_for("pacientes.ficha", pid=pid, tab="evolucion"))


@bp.route("/<int:pid>/odontograma", methods=["POST"])
@roles("doctor")
def guardar_odontograma(pid):
    """Recibe JSON {diente, cara, estado}. cara '' = diente completo; estado '' = borrar."""
    db = get_db()
    obtener_o_404(db, "SELECT id FROM pacientes WHERE id = ?", (pid,))
    data = request.get_json(silent=True) or {}
    try:
        diente = int(data.get("diente"))
    except (TypeError, ValueError):
        abort(400)
    cara = (data.get("cara") or "").upper()
    estado = (data.get("estado") or "").lower()
    notas = (data.get("notas") or "").strip() or None
    if diente not in DIENTES or (cara and cara not in CARAS):
        abort(400)
    if estado and ((cara and estado not in ESTADOS_CARA) or (not cara and estado not in ESTADOS_DIENTE)):
        abort(400)

    if not estado:
        db.execute("DELETE FROM odontograma WHERE paciente_id=? AND diente=? AND cara=?", (pid, diente, cara))
    else:
        if not cara and estado in ("ausente", "implante"):
            # un diente ausente o con implante no conserva estados en sus caras
            db.execute("DELETE FROM odontograma WHERE paciente_id=? AND diente=? AND cara != ''", (pid, diente))
        db.execute("""INSERT INTO odontograma (paciente_id, diente, cara, estado, notas)
                      VALUES (?,?,?,?,?)
                      ON CONFLICT (paciente_id, diente, cara)
                      DO UPDATE SET estado = excluded.estado, notas = excluded.notas,
                                    actualizado_en = datetime('now', 'localtime')""",
                   (pid, diente, cara, estado, notas))
    db.commit()
    filas = db.execute("SELECT diente, cara, estado, notas FROM odontograma WHERE paciente_id = ?", (pid,)).fetchall()
    return jsonify({"ok": True, "odonto": [dict(f) for f in filas]})


@bp.route("/<int:pid>/imprimir")
def imprimir(pid):
    db = get_db()
    p = obtener_o_404(db, "SELECT * FROM pacientes WHERE id = ?", (pid,))
    evoluciones = db.execute(
        """SELECT e.*, u.nombre AS doctor FROM evoluciones e LEFT JOIN usuarios u ON u.id = e.doctor_id
           WHERE e.paciente_id = ? ORDER BY e.fecha, e.id""", (pid,)).fetchall()
    odonto = [dict(f) for f in db.execute(
        "SELECT diente, cara, estado, notas FROM odontograma WHERE paciente_id = ?", (pid,)).fetchall()]
    return render_template("clinica/imprimir.html", p=p, evoluciones=evoluciones, odonto=odonto)
