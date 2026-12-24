# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Capa de persistencia con sqlite3 estándar y migraciones por PRAGMA user_version."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

VERSION_ESQUEMA_ACTUAL = 1

_MIGRACIONES: dict[int, str] = {
    1: """
    CREATE TABLE IF NOT EXISTS usuarios (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        usuario TEXT NOT NULL UNIQUE COLLATE NOCASE,
        nombre TEXT NOT NULL,
        rol TEXT NOT NULL CHECK (rol IN ('admin', 'encargado', 'lectura')),
        hash_contrasena TEXT NOT NULL,
        activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
        creado_en TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS categorias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
        descripcion TEXT NOT NULL DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS proveedores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
        contacto TEXT NOT NULL DEFAULT '',
        telefono TEXT NOT NULL DEFAULT '',
        notas TEXT NOT NULL DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS productos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT NOT NULL UNIQUE COLLATE NOCASE,
        nombre TEXT NOT NULL,
        descripcion TEXT NOT NULL DEFAULT '',
        categoria_id INTEGER NOT NULL,
        proveedor_id INTEGER,
        precio_centavos INTEGER NOT NULL CHECK (precio_centavos >= 0),
        stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
        stock_minimo INTEGER NOT NULL DEFAULT 0 CHECK (stock_minimo >= 0),
        activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
        creado_en TEXT NOT NULL,
        actualizado_en TEXT NOT NULL,
        FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE RESTRICT,
        FOREIGN KEY (proveedor_id) REFERENCES proveedores(id) ON DELETE RESTRICT
    );

    CREATE TABLE IF NOT EXISTS movimientos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        producto_id INTEGER NOT NULL,
        usuario_id INTEGER NOT NULL,
        tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'salida', 'ajuste')),
        cantidad INTEGER NOT NULL CHECK (cantidad != 0),
        stock_anterior INTEGER NOT NULL CHECK (stock_anterior >= 0),
        stock_posterior INTEGER NOT NULL CHECK (stock_posterior >= 0),
        motivo TEXT NOT NULL,
        fecha_utc TEXT NOT NULL,
        FOREIGN KEY (producto_id) REFERENCES productos(id) ON DELETE RESTRICT,
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE RESTRICT
    );

    CREATE INDEX IF NOT EXISTS idx_productos_categoria ON productos(categoria_id);
    CREATE INDEX IF NOT EXISTS idx_productos_proveedor ON productos(proveedor_id);
    CREATE INDEX IF NOT EXISTS idx_productos_activo ON productos(activo);
    CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos(producto_id);
    CREATE INDEX IF NOT EXISTS idx_movimientos_fecha ON movimientos(fecha_utc);
    """,
}


def abrir_conexion(ruta_bd: str | Path) -> sqlite3.Connection:
    """Abre una conexión SQLite configurada con claves foráneas y modo WAL."""
    ruta_str = str(ruta_bd)
    if ruta_str != ":memory:":
        Path(ruta_str).parent.mkdir(parents=True, exist_ok=True)

    # isolation_level=None delega el control explícito de transacciones (BEGIN/COMMIT)
    conexion = sqlite3.connect(
        ruta_str,
        timeout=15.0,
        isolation_level=None,
        check_same_thread=False,
    )
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    conexion.execute("PRAGMA busy_timeout = 10000")
    if ruta_str != ":memory:":
        conexion.execute("PRAGMA journal_mode = WAL")
    return conexion


@contextmanager
def transaccion(
    conexion: sqlite3.Connection, *, inmediata: bool = False
) -> Iterator[sqlite3.Connection]:
    """Ejecuta un bloque dentro de una transacción atómica."""
    inicio = "BEGIN IMMEDIATE" if inmediata else "BEGIN"
    conexion.execute(inicio)
    try:
        yield conexion
        conexion.execute("COMMIT")
    except Exception:
        if conexion.in_transaction:
            conexion.execute("ROLLBACK")
        raise


def inicializar_bd(ruta_bd: str | Path) -> int:
    """Aplica migraciones pendientes usando PRAGMA user_version y devuelve la versión."""
    conexion = abrir_conexion(ruta_bd)
    try:
        version_actual = int(conexion.execute("PRAGMA user_version").fetchone()[0])
        for version in sorted(_MIGRACIONES):
            if version > version_actual:
                with transaccion(conexion, inmediata=True):
                    # executescript hace commit implícito; ejecutamos sentencia por sentencia
                    for sentencia in _MIGRACIONES[version].split(";"):
                        limpia = sentencia.strip()
                        if limpia:
                            conexion.execute(limpia)
                    conexion.execute(f"PRAGMA user_version = {version}")
                version_actual = version
        return version_actual
    finally:
        conexion.close()
