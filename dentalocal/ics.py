"""Exporta citas en formato iCalendar (.ics), importable en Google Calendar, Outlook y Apple Calendar.

Las horas se escriben como hora local «flotante» (sin zona), así el calendario las muestra
a la hora de la clínica. Cada cita tiene un UID estable, por lo que al volver a importar el
archivo el calendario actualiza la cita en lugar de duplicarla.
"""
from datetime import datetime, timezone

ESTADOS_ETIQUETA = {
    "programada": "Programada",
    "confirmada": "Confirmada",
    "atendida": "Atendida",
    "no_asistio": "No asistió",
    "cancelada": "Cancelada",
}


def _esc(texto):
    """Escapa el texto según RFC 5545 (barras, punto y coma, coma y saltos de línea)."""
    t = str(texto or "")
    t = t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return t.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "")


def _plegar(linea):
    """RFC 5545: ninguna línea debe pasar de 75 octetos; se continúa con un espacio al inicio."""
    partes, actual, octetos, limite = [], "", 0, 75
    for ch in linea:
        n = len(ch.encode("utf-8"))
        if octetos + n > limite:
            partes.append(actual)
            actual, octetos, limite = ch, n, 74
        else:
            actual += ch
            octetos += n
    partes.append(actual)
    return "\r\n ".join(partes)


def _fecha(hora_bd):
    """'2026-12-12 09:30' -> '20261212T093000'."""
    return datetime.strptime(hora_bd, "%Y-%m-%d %H:%M").strftime("%Y%m%dT%H%M%S")


def construir_ics(citas, nombre_calendario, clinica=""):
    """citas: filas con id, inicio, fin, motivo, estado, nombres, apellidos y doctor."""
    ahora = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lineas = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//MilesDental//Agenda//ES",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        _plegar(f"X-WR-CALNAME:{_esc(nombre_calendario)}"),
    ]
    for c in citas:
        cancelada = c["estado"] == "cancelada"
        paciente = f"{c['nombres']} {c['apellidos']}".strip()
        resumen = f"Cita: {paciente}"
        if cancelada:
            resumen = f"CANCELADA - {resumen}"
        descripcion = f"Doctor(a): {c['doctor']}\nEstado: {ESTADOS_ETIQUETA.get(c['estado'], c['estado'])}"
        if c["motivo"]:
            descripcion += f"\nMotivo: {c['motivo']}"
        lineas += [
            "BEGIN:VEVENT",
            f"UID:cita-{c['id']}@milesdental",
            f"DTSTAMP:{ahora}",
            f"DTSTART:{_fecha(c['inicio'])}",
            f"DTEND:{_fecha(c['fin'])}",
            _plegar(f"SUMMARY:{_esc(resumen)}"),
            _plegar(f"DESCRIPTION:{_esc(descripcion)}"),
            _plegar(f"LOCATION:{_esc(clinica)}") if clinica else None,
            "STATUS:CANCELLED" if cancelada else "STATUS:CONFIRMED",
            "TRANSP:OPAQUE",
            "END:VEVENT",
        ]
    lineas.append("END:VCALENDAR")
    return "\r\n".join(l for l in lineas if l) + "\r\n"
