-- Esquema de la base de datos de MilesDental (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS config (
    clave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    usuario TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('admin', 'doctor', 'recepcion', 'asistente')),
    color TEXT NOT NULL DEFAULT '#2f7d6d',
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pacientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombres TEXT NOT NULL,
    apellidos TEXT NOT NULL,
    dpi TEXT,
    fecha_nacimiento TEXT,
    sexo TEXT,
    telefono TEXT,
    email TEXT,
    direccion TEXT,
    ocupacion TEXT,
    contacto_emergencia TEXT,
    alergias TEXT,
    antecedentes TEXT,
    medicamentos TEXT,
    notas TEXT,
    activo INTEGER NOT NULL DEFAULT 1,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_pacientes_nombre ON pacientes (apellidos, nombres);

CREATE TABLE IF NOT EXISTS citas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL REFERENCES pacientes (id) ON DELETE CASCADE,
    doctor_id INTEGER NOT NULL REFERENCES usuarios (id),
    inicio TEXT NOT NULL,   -- 'YYYY-MM-DD HH:MM'
    fin TEXT NOT NULL,
    motivo TEXT,
    estado TEXT NOT NULL DEFAULT 'programada'
        CHECK (estado IN ('programada', 'confirmada', 'atendida', 'no_asistio', 'cancelada')),
    notas TEXT,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_citas_inicio ON citas (inicio);

CREATE TABLE IF NOT EXISTS evoluciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL REFERENCES pacientes (id) ON DELETE CASCADE,
    doctor_id INTEGER REFERENCES usuarios (id),
    fecha TEXT NOT NULL,
    motivo TEXT,
    diagnostico TEXT,
    tratamiento TEXT,
    indicaciones TEXT,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Odontograma: una fila por diente y cara. cara = '' significa el diente completo.
CREATE TABLE IF NOT EXISTS odontograma (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL REFERENCES pacientes (id) ON DELETE CASCADE,
    diente INTEGER NOT NULL,
    cara TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL,
    notas TEXT,
    actualizado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (paciente_id, diente, cara)
);

CREATE TABLE IF NOT EXISTS tratamientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    precio REAL NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS presupuestos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL REFERENCES pacientes (id) ON DELETE CASCADE,
    doctor_id INTEGER REFERENCES usuarios (id),
    fecha TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'borrador'
        CHECK (estado IN ('borrador', 'aprobado', 'rechazado', 'completado')),
    notas TEXT,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS presupuesto_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    presupuesto_id INTEGER NOT NULL REFERENCES presupuestos (id) ON DELETE CASCADE,
    tratamiento_id INTEGER REFERENCES tratamientos (id),
    descripcion TEXT NOT NULL,
    diente TEXT,
    cantidad INTEGER NOT NULL DEFAULT 1,
    precio_unitario REAL NOT NULL DEFAULT 0,
    descuento REAL NOT NULL DEFAULT 0,   -- monto en Q
    realizado INTEGER NOT NULL DEFAULT 0,
    realizado_en TEXT
);

CREATE TABLE IF NOT EXISTS pagos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paciente_id INTEGER NOT NULL REFERENCES pacientes (id) ON DELETE CASCADE,
    presupuesto_id INTEGER REFERENCES presupuestos (id) ON DELETE SET NULL,
    fecha TEXT NOT NULL,
    monto REAL NOT NULL CHECK (monto > 0),
    metodo TEXT NOT NULL CHECK (metodo IN ('efectivo', 'tarjeta', 'transferencia', 'cheque', 'otro')),
    referencia TEXT,
    notas TEXT,
    usuario_id INTEGER REFERENCES usuarios (id),
    anulado INTEGER NOT NULL DEFAULT 0,
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_pagos_fecha ON pagos (fecha);

CREATE TABLE IF NOT EXISTS gastos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    categoria TEXT NOT NULL,
    descripcion TEXT,
    monto REAL NOT NULL CHECK (monto > 0),
    usuario_id INTEGER REFERENCES usuarios (id),
    creado_en TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS inventario (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    categoria TEXT,
    unidad TEXT NOT NULL DEFAULT 'unidad',
    stock REAL NOT NULL DEFAULT 0,
    stock_minimo REAL NOT NULL DEFAULT 0,
    costo_unitario REAL NOT NULL DEFAULT 0,
    proveedor TEXT,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS inventario_movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES inventario (id) ON DELETE CASCADE,
    fecha TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'salida', 'ajuste')),
    cantidad REAL NOT NULL,
    notas TEXT,
    usuario_id INTEGER REFERENCES usuarios (id)
);
