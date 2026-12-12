"""Carga datos de ejemplo para probar MilesDental (solo si la base no tiene pacientes).

Uso:  python cargar_demo.py [carpeta_de_datos]
Usuario creado: admin / admin123  (cámbialo antes de usar con pacientes reales)
"""
import os
import random
import sys
from datetime import date, datetime, timedelta

if len(sys.argv) > 1:
    os.environ["DENTALOCAL_DATOS"] = sys.argv[1]

from werkzeug.security import generate_password_hash  # noqa: E402

from dentalocal import create_app  # noqa: E402
from dentalocal.db import get_db  # noqa: E402

NOMBRES = ["María José", "Carlos", "Ana Lucía", "José Luis", "Sofía", "Diego", "Valeria", "Luis Fernando",
           "Gabriela", "Andrés", "Daniela", "Javier", "Camila", "Pablo", "Isabel", "Ricardo"]
APELLIDOS = ["García López", "Méndez Castillo", "Hernández Ruiz", "Morales Pérez", "Rodríguez Ávila",
             "Castillo Juárez", "Ramírez Orellana", "Gómez Barrios", "Estrada Solís", "Pineda Cifuentes",
             "Monterroso Paz", "Aguilar Cano", "Chávez Lemus", "Ortiz Recinos", "Figueroa Arana", "Reyes Vásquez"]


def main():
    random.seed(7)
    app = create_app({"TESTING": True})
    with app.app_context():
        db = get_db()
        if db.execute("SELECT COUNT(*) FROM pacientes").fetchone()[0]:
            print("La base ya tiene pacientes; no se cargó nada.")
            return
        if not db.execute("SELECT 1 FROM usuarios").fetchone():
            db.execute("INSERT INTO usuarios (nombre, usuario, password_hash, rol, color) VALUES (?,?,?,?,?)",
                       ("Dra. Ana Morales", "admin", generate_password_hash("admin123"), "admin", "#2f7d6d"))
        db.execute("INSERT OR IGNORE INTO usuarios (nombre, usuario, password_hash, rol, color) VALUES (?,?,?,?,?)",
                   ("Dr. Carlos Paz", "carlos", generate_password_hash("carlos123"), "doctor", "#3a6fd8"))
        db.execute("INSERT OR IGNORE INTO usuarios (nombre, usuario, password_hash, rol, color) VALUES (?,?,?,?,?)",
                   ("Marta Recepción", "marta", generate_password_hash("marta123"), "recepcion", "#b5651d"))
        db.execute("UPDATE config SET valor='Clínica Dental Sonrisas' WHERE clave='clinica_nombre'")
        db.execute("UPDATE config SET valor='6a. Avenida 12-34, Zona 10, Guatemala' WHERE clave='clinica_direccion'")
        db.execute("UPDATE config SET valor='2333-4455' WHERE clave='clinica_telefono'")
        doctores = [r[0] for r in db.execute("SELECT id FROM usuarios WHERE rol IN ('admin','doctor')")]
        tratamientos = db.execute("SELECT id, nombre, precio FROM tratamientos").fetchall()

        pids = []
        for i in range(16):
            nac = date(1960 + random.randint(0, 50), random.randint(1, 12), random.randint(1, 28))
            cur = db.execute(
                """INSERT INTO pacientes (nombres, apellidos, dpi, fecha_nacimiento, sexo, telefono, email,
                   direccion, alergias, antecedentes, creado_en) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (NOMBRES[i], APELLIDOS[i], f"{random.randint(1000, 3999)} {random.randint(10000, 99999)} 0101",
                 nac.isoformat(), random.choice(["Femenino", "Masculino"]),
                 f"{random.choice([3, 4, 5])}{random.randint(100, 999)}-{random.randint(1000, 9999)}",
                 None, "Ciudad de Guatemala",
                 "Penicilina" if i in (2, 9) else None, "Hipertensión controlada" if i == 5 else None,
                 (datetime.now() - timedelta(days=random.randint(0, 120))).strftime("%Y-%m-%d %H:%M:%S")))
            pids.append(cur.lastrowid)

        hoy = date.today()
        lunes = hoy - timedelta(days=hoy.weekday())
        motivos = ["Limpieza", "Evaluación", "Control", "Resina", "Endodoncia", "Extracción", "Control de ortodoncia"]
        for d in range(-7, 12):
            dia = lunes + timedelta(days=d)
            if dia.weekday() == 6:
                continue
            for _ in range(random.randint(2, 5)):
                h = random.choice([8, 9, 10, 11, 14, 15, 16, 17])
                m = random.choice([0, 30])
                ini = datetime(dia.year, dia.month, dia.day, h, m)
                fin = ini + timedelta(minutes=random.choice([30, 45, 60]))
                doc = random.choice(doctores)
                choque = db.execute("SELECT 1 FROM citas WHERE doctor_id=? AND inicio < ? AND fin > ?",
                                    (doc, fin.strftime("%Y-%m-%d %H:%M"), ini.strftime("%Y-%m-%d %H:%M"))).fetchone()
                if choque:
                    continue
                estado = ("atendida" if random.random() < .85 else "no_asistio") if dia < hoy else \
                         random.choice(["programada", "confirmada"])
                db.execute("INSERT INTO citas (paciente_id, doctor_id, inicio, fin, motivo, estado) VALUES (?,?,?,?,?,?)",
                           (random.choice(pids), doc, ini.strftime("%Y-%m-%d %H:%M"), fin.strftime("%Y-%m-%d %H:%M"),
                            random.choice(motivos), estado))

        # odontograma, evolución, presupuestos y pagos para algunos pacientes
        for pid in pids[:10]:
            for _ in range(random.randint(2, 6)):
                diente = random.choice([11, 12, 14, 16, 17, 21, 24, 26, 27, 36, 37, 46, 47, 45, 35])
                cara = random.choice(["O", "M", "D", "V", "L"])
                db.execute("INSERT OR IGNORE INTO odontograma (paciente_id, diente, cara, estado) VALUES (?,?,?,?)",
                           (pid, diente, cara, random.choice(["caries", "caries", "obturado", "sellante"])))
            if random.random() < .5:
                db.execute("INSERT OR IGNORE INTO odontograma (paciente_id, diente, cara, estado) VALUES (?,?,'',?)",
                           (pid, random.choice([18, 28, 38, 48]), "ausente"))
            if random.random() < .4:
                db.execute("INSERT OR IGNORE INTO odontograma (paciente_id, diente, cara, estado) VALUES (?,?,'',?)",
                           (pid, random.choice([36, 46]), random.choice(["endodoncia", "corona"])))
            f = (hoy - timedelta(days=random.randint(5, 40))).isoformat()
            db.execute("""INSERT INTO evoluciones (paciente_id, doctor_id, fecha, motivo, diagnostico, tratamiento, indicaciones)
                          VALUES (?,?,?,?,?,?,?)""",
                       (pid, doctores[0], f, "Dolor al masticar", "Caries profunda en pieza 36",
                        "Anestesia local, remoción de caries y resina compuesta 36 OD", "Evitar alimentos duros 24 h"))
            cur = db.execute("INSERT INTO presupuestos (paciente_id, doctor_id, fecha, estado) VALUES (?,?,?,?)",
                             (pid, random.choice(doctores), f, random.choice(["aprobado", "aprobado", "borrador", "completado"])))
            prid = cur.lastrowid
            estado_pr = db.execute("SELECT estado FROM presupuestos WHERE id = ?", (prid,)).fetchone()[0]
            total = 0
            for t in random.sample(list(tratamientos), random.randint(2, 4)):
                hecho = 1 if estado_pr == 'completado' or (estado_pr == 'aprobado' and random.random() < .5) else 0
                db.execute("""INSERT INTO presupuesto_items (presupuesto_id, tratamiento_id, descripcion, diente,
                              cantidad, precio_unitario, realizado, realizado_en) VALUES (?,?,?,?,?,?,?,?)""",
                           (prid, t["id"], t["nombre"], random.choice(["", "16", "26", "36", "46"]), 1, t["precio"],
                            hecho, f if hecho else None))
                total += t["precio"]
            if estado_pr != 'borrador' and random.random() < .8:
                db.execute("""INSERT INTO pagos (paciente_id, presupuesto_id, fecha, monto, metodo, usuario_id)
                              VALUES (?,?,?,?,?,?)""",
                           (pid, prid, random.choice([f, hoy.isoformat()]), round(total * random.choice([.3, .5, 1]), 2),
                            random.choice(["efectivo", "tarjeta", "transferencia"]), doctores[0]))

        for nombre, cat, unidad, stock, minimo, costo in [
            ("Lidocaína 2% con epinefrina", "Anestesia", "cartucho", 42, 20, 7.5),
            ("Resina compuesta A2", "Resinas y restauración", "jeringa", 3, 4, 185),
            ("Guantes de nitrilo talla M", "Bioseguridad", "caja", 6, 3, 95),
            ("Agujas cortas 30G", "Anestesia", "caja", 1, 2, 120),
            ("Limas K #15-40", "Endodoncia", "paquete", 5, 2, 140),
            ("Eyectores de saliva", "Desechables", "paquete", 12, 4, 35),
        ]:
            db.execute("""INSERT INTO inventario (nombre, categoria, unidad, stock, stock_minimo, costo_unitario)
                          VALUES (?,?,?,?,?,?)""", (nombre, cat, unidad, stock, minimo, costo))
        for d, cat, monto in [(2, "Materiales", 850), (5, "Laboratorio", 1200), (0, "Servicios (luz, agua, internet)", 640)]:
            db.execute("INSERT INTO gastos (fecha, categoria, monto) VALUES (?,?,?)",
                       ((hoy - timedelta(days=d)).isoformat(), cat, monto))
        db.commit()
    print("Datos de ejemplo cargados. Usuarios: admin/admin123, carlos/carlos123, marta/marta123")


if __name__ == "__main__":
    main()
