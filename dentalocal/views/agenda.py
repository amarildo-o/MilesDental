"""Agenda de citas: vista semanal/diaria por doctor, alta, edición y cambio de estado."""
from datetime import date, datetime, timedelta

from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for

from ..db import get_config, get_db, normalizar
from ..ics import construir_ics
from .util import form_int, form_str, obtener_o_404, requerido

bp = Blueprint("agenda", __name__, url_prefix="/agenda")

ESTADOS = {
    "programada": "Programada",
    "confirmada": "Confirmada",
    "atendida": "Atendida",
    "no_asistio": "No asistió",
    "cancelada": "Cancelada",
}
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def _min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _doctores(db):
    return db.execute(
        "SELECT id, nombre, color FROM usuarios WHERE activo = 1 AND rol IN ('doctor', 'admin') ORDER BY nombre"
    ).fetchall()


@bp.route("/")
def ver():
    db = get_db()
    cfg = get_config()
    vista = request.args.get("vista", "semana")
    try:
        ref = datetime.strptime(request.args.get("fecha", ""), "%Y-%m-%d").date()
    except ValueError:
        ref = date.today()

    doctores = _doctores(db)
    doctor_id = request.args.get("doctor", type=int)
    if doctor_id is None and g.user["rol"] == "doctor":
        doctor_id = g.user["id"]

    if vista == "dia":
        dias = [ref]
        anterior, siguiente = ref - timedelta(days=1), ref + timedelta(days=1)
    else:
        lunes = ref - timedelta(days=ref.weekday())
        dias = [lunes + timedelta(days=i) for i in range(7)]
        anterior, siguiente = lunes - timedelta(days=7), lunes + timedelta(days=7)

    sql = """SELECT c.*, p.nombres, p.apellidos, p.telefono, u.nombre AS doctor, u.color
             FROM citas c JOIN pacientes p ON p.id = c.paciente_id JOIN usuarios u ON u.id = c.doctor_id
             WHERE c.inicio >= ? AND c.inicio < ?"""
    params = [dias[0].isoformat(), (dias[-1] + timedelta(days=1)).isoformat()]
    if doctor_id:
        sql += " AND c.doctor_id = ?"
        params.append(doctor_id)
    if not request.args.get("canceladas"):
        sql += " AND c.estado != 'cancelada'"
    citas = db.execute(sql + " ORDER BY c.inicio", params).fetchall()

    # en vista semanal ocultar el domingo si no tiene citas
    if vista != "dia" and not any(c["inicio"][:10] == dias[6].isoformat() for c in citas):
        dias = dias[:6]

    ini, fin = _min(cfg.get("agenda_inicio") or "08:00"), _min(cfg.get("agenda_fin") or "19:00")
    paso = int(cfg.get("agenda_intervalo") or 30)
    for c in citas:  # ampliar el rango si hay citas fuera del horario
        ini = min(ini, _min(c["inicio"][11:16]) // 60 * 60)
        fin = max(fin, -(-_min(c["fin"][11:16]) // 60) * 60)
    slots = [f"{m // 60:02d}:{m % 60:02d}" for m in range(ini, fin, paso)]
    px_min = 1.6  # alto en pixeles de cada minuto

    por_dia = {d.isoformat(): [] for d in dias}
    for c in citas:
        clave = c["inicio"][:10]
        if clave in por_dia:
            top = (_min(c["inicio"][11:16]) - ini) * px_min
            alto = max((_min(c["fin"][11:16]) - _min(c["inicio"][11:16])) * px_min, 22)
            por_dia[clave].append({"c": c, "top": top, "alto": alto})
    _columnas_solapadas(por_dia)

    return render_template(
        "agenda/semana.html", dias=dias, por_dia=por_dia, slots=slots, paso=paso, px_min=px_min,
        ini=ini, vista=vista, ref=ref, anterior=anterior, siguiente=siguiente, doctores=doctores,
        doctor_id=doctor_id, ESTADOS=ESTADOS, DIAS_CORTOS=DIAS_CORTOS,
        alto_total=(fin - ini) * px_min,
    )


def _columnas_solapadas(por_dia):
    """Reparte en columnas las citas que se cruzan para que no se tapen."""
    for lista in por_dia.values():
        lista.sort(key=lambda x: x["top"])
        grupo, fin_grupo = [], -1
        for item in lista + [None]:
            if item is None or item["top"] >= fin_grupo:
                cols = []
                for it in grupo:
                    for i, fin_col in enumerate(cols):
                        if it["top"] >= fin_col:
                            cols[i] = it["top"] + it["alto"]
                            it["col"] = i
                            break
                    else:
                        it["col"] = len(cols)
                        cols.append(it["top"] + it["alto"])
                for it in grupo:
                    it["ncols"] = max(len(cols), 1)
                grupo, fin_grupo = [], -1
            if item is not None:
                grupo.append(item)
                fin_grupo = max(fin_grupo, item["top"] + item["alto"])


def _choque(db, doctor_id, inicio, fin, excluir=0):
    return db.execute(
        """SELECT c.inicio, c.fin, p.nombres, p.apellidos FROM citas c JOIN pacientes p ON p.id = c.paciente_id
           WHERE c.doctor_id = ? AND c.estado != 'cancelada' AND c.id != ?
           AND c.inicio < ? AND c.fin > ?""",
        (doctor_id, excluir, fin, inicio),
    ).fetchone()


@bp.route("/exportar.ics")
def exportar_ics():
    """Descarga la agenda como archivo .ics para importarla al calendario del doctor.
    Un doctor solo puede exportar su propia agenda."""
    db = get_db()
    doctor_id = request.args.get("doctor", type=int)
    if g.user["rol"] == "doctor":
        doctor_id = g.user["id"]
    hoy = date.today()
    try:
        desde = datetime.strptime(request.args.get("desde", ""), "%Y-%m-%d").date()
    except ValueError:
        desde = hoy - timedelta(days=30)
    try:
        hasta = datetime.strptime(request.args.get("hasta", ""), "%Y-%m-%d").date()
    except ValueError:
        hasta = hoy + timedelta(days=365)
    if hasta < desde:
        flash("El rango de fechas para exportar no es válido.", "error")
        return redirect(url_for("agenda.ver"))

    sql = """SELECT c.id, c.inicio, c.fin, c.motivo, c.estado, p.nombres, p.apellidos, u.nombre AS doctor
             FROM citas c JOIN pacientes p ON p.id = c.paciente_id JOIN usuarios u ON u.id = c.doctor_id
             WHERE c.inicio >= ? AND c.inicio < ?"""
    params = [desde.isoformat(), (hasta + timedelta(days=1)).isoformat()]
    if doctor_id:
        doc = obtener_o_404(db, "SELECT id, nombre FROM usuarios WHERE id = ?", (doctor_id,))
        sql += " AND c.doctor_id = ?"
        params.append(doctor_id)
        nombre_cal = f"Agenda {doc['nombre']}"
        slug = normalizar(doc["nombre"]).replace(" ", "_")
    else:
        nombre_cal, slug = "Agenda clínica", "todos"
    filas = db.execute(sql + " ORDER BY c.inicio", params).fetchall()
    clinica = get_config().get("clinica_nombre", "")
    cuerpo = construir_ics(filas, nombre_cal, clinica)
    return Response(cuerpo, mimetype="text/calendar",
                    headers={"Content-Disposition": f'attachment; filename="agenda_{slug}.ics"'})


@bp.route("/cita/nueva", methods=["GET", "POST"])
@bp.route("/cita/<int:cid>", methods=["GET", "POST"])
def cita(cid=None):
    db = get_db()
    c = obtener_o_404(
        db, """SELECT c.*, p.nombres, p.apellidos FROM citas c JOIN pacientes p ON p.id = c.paciente_id
               WHERE c.id = ?""", (cid,)) if cid else None
    doctores = _doctores(db)
    if request.method == "POST":
        paciente_id, doctor_id = form_int("paciente_id"), form_int("doctor_id")
        fecha, hora = form_str("fecha"), form_str("hora")
        duracion = form_int("duracion", 30) or 30
        motivo, notas, estado = form_str("motivo"), form_str("notas"), form_str("estado", "programada")
        if estado not in ESTADOS:
            estado = "programada"
        if requerido(paciente=paciente_id, doctor=doctor_id, fecha=fecha, hora=hora):
            try:
                ini = datetime.strptime(f"{fecha} {hora}", "%Y-%m-%d %H:%M")
            except ValueError:
                flash("Fecha u hora no válida.", "error")
            else:
                fin = ini + timedelta(minutes=duracion)
                s_ini, s_fin = ini.strftime("%Y-%m-%d %H:%M"), fin.strftime("%Y-%m-%d %H:%M")
                choque = _choque(db, doctor_id, s_ini, s_fin, cid or 0) if estado != "cancelada" else None
                if choque and not request.form.get("forzar"):
                    flash(f"Ese horario se cruza con la cita de {choque['nombres']} {choque['apellidos']} "
                          f"({choque['inicio'][11:]}–{choque['fin'][11:]}). Marca «Guardar de todas formas» "
                          "si quieres agendarla igual.", "error")
                else:
                    if c:
                        db.execute("""UPDATE citas SET paciente_id=?, doctor_id=?, inicio=?, fin=?, motivo=?,
                                      estado=?, notas=? WHERE id=?""",
                                   (paciente_id, doctor_id, s_ini, s_fin, motivo, estado, notas, cid))
                    else:
                        db.execute("""INSERT INTO citas (paciente_id, doctor_id, inicio, fin, motivo, estado, notas)
                                      VALUES (?,?,?,?,?,?,?)""",
                                   (paciente_id, doctor_id, s_ini, s_fin, motivo, estado, notas))
                    db.commit()
                    flash("Cita guardada.", "ok")
                    return redirect(url_for("agenda.ver", fecha=fecha, doctor=request.args.get("volver_doctor")))
        # repoblar el formulario con lo enviado
        pac = db.execute("SELECT nombres, apellidos FROM pacientes WHERE id = ?", (paciente_id or 0,)).fetchone()
        valores = {"paciente_id": paciente_id, "paciente": f"{pac['nombres']} {pac['apellidos']}" if pac else "",
                   "doctor_id": doctor_id, "fecha": fecha, "hora": hora, "duracion": duracion,
                   "motivo": motivo, "notas": notas, "estado": estado}
    elif c:
        dur = int((datetime.strptime(c["fin"], "%Y-%m-%d %H:%M")
                   - datetime.strptime(c["inicio"], "%Y-%m-%d %H:%M")).total_seconds() // 60)
        valores = {"paciente_id": c["paciente_id"], "paciente": f"{c['nombres']} {c['apellidos']}",
                   "doctor_id": c["doctor_id"], "fecha": c["inicio"][:10], "hora": c["inicio"][11:16],
                   "duracion": dur, "motivo": c["motivo"] or "", "notas": c["notas"] or "", "estado": c["estado"]}
    else:
        pid = request.args.get("paciente", type=int)
        pac = db.execute("SELECT nombres, apellidos FROM pacientes WHERE id = ?", (pid or 0,)).fetchone()
        doc = request.args.get("doctor", type=int) or (g.user["id"] if g.user["rol"] == "doctor" else None)
        valores = {"paciente_id": pid if pac else None,
                   "paciente": f"{pac['nombres']} {pac['apellidos']}" if pac else "",
                   "doctor_id": doc, "fecha": request.args.get("fecha", date.today().isoformat()),
                   "hora": request.args.get("hora", ""), "duracion": 30, "motivo": "", "notas": "",
                   "estado": "programada"}
    return render_template("agenda/cita_form.html", c=c, v=valores, doctores=doctores, ESTADOS=ESTADOS)


@bp.route("/cita/<int:cid>/estado", methods=["POST"])
def cambiar_estado(cid):
    db = get_db()
    estado = form_str("estado")
    if estado in ESTADOS:
        db.execute("UPDATE citas SET estado = ? WHERE id = ?", (estado, cid))
        db.commit()
        flash(f"Cita marcada como «{ESTADOS[estado]}».", "ok")
    return redirect(request.form.get("volver") or url_for("agenda.ver"))


@bp.route("/cita/<int:cid>/eliminar", methods=["POST"])
def eliminar(cid):
    db = get_db()
    c = obtener_o_404(db, "SELECT inicio FROM citas WHERE id = ?", (cid,))
    db.execute("DELETE FROM citas WHERE id = ?", (cid,))
    db.commit()
    flash("Cita eliminada.", "ok")
    return redirect(url_for("agenda.ver", fecha=c["inicio"][:10]))
