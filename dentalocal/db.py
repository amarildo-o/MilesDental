"""Conexión a SQLite, creación del esquema y respaldos."""
import os
import sqlite3
import unicodedata
from datetime import datetime
from pathlib import Path

from flask import current_app, g

TRATAMIENTOS_INICIALES = [
    ("Consulta y diagnóstico", 150),
    ("Limpieza dental (profilaxis)", 300),
    ("Aplicación de flúor", 150),
    ("Sellante de fosas y fisuras (por diente)", 150),
    ("Resina (1 cara)", 350),
    ("Resina (2 o más caras)", 500),
    ("Amalgama", 300),
    ("Extracción simple", 300),
    ("Extracción de tercera molar", 900),
    ("Endodoncia unirradicular", 1500),
    ("Endodoncia multirradicular", 2500),
    ("Corona de porcelana", 3000),
    ("Incrustación", 1800),
    ("Radiografía periapical", 75),
    ("Blanqueamiento", 2000),
    ("Raspado y alisado radicular (por cuadrante)", 600),
    ("Prótesis removible", 3500),
    ("Implante dental", 9000),
    ("Control de ortodoncia", 350),
]


def normalizar(texto):
    """Minúsculas y sin tildes, para que 'perez' encuentre 'Pérez'."""
    if texto is None:
        return None
    t = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(
            current_app.config["DATABASE"], timeout=15, detect_types=sqlite3.PARSE_DECLTYPES
        )
        conn.row_factory = sqlite3.Row
        conn.create_function("norm", 1, normalizar, deterministic=True)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        g.db = conn
    return g.db


def close_db(_e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


USUARIOS_NUEVA_DDL = """
CREATE TABLE usuarios_nueva (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    usuario TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('admin', 'doctor', 'recepcion', 'asistente')),
    color TEXT NOT NULL DEFAULT '#2f7d6d',
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
)"""


def _migrar_rol_asistente(app, conn):
    """Bases creadas antes del rol 'asistente': reconstruye la tabla usuarios, porque SQLite
    no permite cambiar un CHECK. Hace respaldo antes de tocar nada."""
    fila = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='usuarios'").fetchone()
    if fila is None or "'asistente'" in fila[0]:
        return
    conn.commit()
    backup_db(app, motivo="pre_asistente")
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("BEGIN")
        conn.execute(USUARIOS_NUEVA_DDL)
        conn.execute("""INSERT INTO usuarios_nueva (id, nombre, usuario, password_hash, rol, color, activo, creado_en)
                        SELECT id, nombre, usuario, password_hash, rol, color, activo, creado_en FROM usuarios""")
        conn.execute("DROP TABLE usuarios")
        conn.execute("ALTER TABLE usuarios_nueva RENAME TO usuarios")
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise sqlite3.IntegrityError("La migración de usuarios dejó referencias rotas.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def init_db(app):
    """Crea las tablas si no existen y carga datos iniciales."""
    db_path = app.config["DATABASE"]
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode = WAL")  # mejor con varios equipos a la vez
        _migrar_rol_asistente(app, conn)
        schema = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
        conn.executescript(schema)
        if conn.execute("SELECT COUNT(*) FROM tratamientos").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO tratamientos (nombre, precio) VALUES (?, ?)", TRATAMIENTOS_INICIALES
            )
        defaults = {
            "clinica_nombre": "Mi Clínica Dental",
            "clinica_direccion": "",
            "clinica_telefono": "",
            "clinica_nit": "",
            "moneda": "Q",
            "agenda_inicio": "08:00",
            "agenda_fin": "19:00",
            "agenda_intervalo": "30",
            "ips_permitidas": "",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO config (clave, valor) VALUES (?, ?)", (k, v))
        conn.commit()
    finally:
        conn.close()


def get_config():
    rows = get_db().execute("SELECT clave, valor FROM config").fetchall()
    return {r["clave"]: r["valor"] for r in rows}


def backup_db(app, motivo="manual", conservar=30):
    """Copia segura de la base (funciona aunque esté en uso). Devuelve la ruta del respaldo."""
    backup_dir = Path(app.config["BACKUP_DIR"])
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"dentalocal_{stamp}_{motivo}.db"
    src = sqlite3.connect(app.config["DATABASE"])
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    # conservar solo los más recientes
    respaldos = sorted(backup_dir.glob("dentalocal_*.db"), key=os.path.getmtime, reverse=True)
    for viejo in respaldos[conservar:]:
        try:
            viejo.unlink()
        except OSError:
            pass
    return dest


def backup_diario(app):
    """Hace un respaldo automático si hoy no se ha hecho ninguno."""
    backup_dir = Path(app.config["BACKUP_DIR"])
    hoy = datetime.now().strftime("%Y%m%d")
    if backup_dir.exists() and any(backup_dir.glob(f"dentalocal_{hoy}_*.db")):
        return None
    if not Path(app.config["DATABASE"]).exists():
        return None
    return backup_db(app, motivo="auto")
