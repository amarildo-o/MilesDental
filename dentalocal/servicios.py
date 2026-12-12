"""Cálculos de negocio reutilizables (saldos, totales)."""

ITEM_TOTAL = "(i.cantidad * i.precio_unitario - i.descuento)"


def total_presupuesto(db, presupuesto_id):
    return db.execute(
        f"SELECT COALESCE(SUM({ITEM_TOTAL}), 0) FROM presupuesto_items i WHERE i.presupuesto_id = ?",
        (presupuesto_id,),
    ).fetchone()[0]


def pagado_presupuesto(db, presupuesto_id):
    return db.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE presupuesto_id = ? AND anulado = 0",
        (presupuesto_id,),
    ).fetchone()[0]


def estado_cuenta(db, paciente_id):
    """Cargos = tratamientos de presupuestos aprobados/completados. Saldo = cargos - pagos."""
    cargos = db.execute(
        f"""SELECT COALESCE(SUM({ITEM_TOTAL}), 0)
            FROM presupuesto_items i JOIN presupuestos p ON p.id = i.presupuesto_id
            WHERE p.paciente_id = ? AND p.estado IN ('aprobado', 'completado')""",
        (paciente_id,),
    ).fetchone()[0]
    pagos = db.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE paciente_id = ? AND anulado = 0",
        (paciente_id,),
    ).fetchone()[0]
    return {"cargos": cargos, "pagos": pagos, "saldo": round(cargos - pagos, 2)}


SQL_SALDOS = f"""
    SELECT pa.id, pa.nombres, pa.apellidos, pa.telefono,
           COALESCE(c.cargos, 0) AS cargos, COALESCE(pg.pagos, 0) AS pagos,
           ROUND(COALESCE(c.cargos, 0) - COALESCE(pg.pagos, 0), 2) AS saldo
    FROM pacientes pa
    LEFT JOIN (
        SELECT p.paciente_id, SUM({ITEM_TOTAL}) AS cargos
        FROM presupuesto_items i JOIN presupuestos p ON p.id = i.presupuesto_id
        WHERE p.estado IN ('aprobado', 'completado') GROUP BY p.paciente_id
    ) c ON c.paciente_id = pa.id
    LEFT JOIN (
        SELECT paciente_id, SUM(monto) AS pagos FROM pagos WHERE anulado = 0 GROUP BY paciente_id
    ) pg ON pg.paciente_id = pa.id
"""


def pacientes_con_saldo(db, limite=None):
    sql = SQL_SALDOS + " WHERE ROUND(COALESCE(c.cargos, 0) - COALESCE(pg.pagos, 0), 2) > 0 ORDER BY saldo DESC"
    if limite:
        sql += f" LIMIT {int(limite)}"
    return db.execute(sql).fetchall()
