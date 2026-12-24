# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Fábrica de la aplicación FastAPI y configuración de OpenAPI."""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from inventario import __version__
from inventario.bd import abrir_conexion, inicializar_bd, transaccion
from inventario.config import Configuracion, ErrorConfiguracion, cargar_configuracion
from inventario.errores import registrar_manejadores_error
from inventario.rutas import (
    auth,
    categorias,
    movimientos,
    productos,
    proveedores,
    reportes,
    salud,
    usuarios,
)
from inventario.seguridad import LimitadorIntentos, ahora_utc_iso, hashear_contrasena

_PATRON_USUARIO = re.compile(r"^[a-zA-Z0-9._-]+$")

ETIQUETAS_OPENAPI = [
    {
        "name": "Salud",
        "description": "Comprobación de disponibilidad del servicio y de la base de datos SQLite.",
    },
    {
        "name": "Autenticación",
        "description": "Emisión de tokens JWT HS256 (OAuth2 Password) y consulta del perfil activo.",
    },
    {
        "name": "Usuarios",
        "description": "Administración de cuentas y roles (`admin`, `encargado`, `lectura`). Exclusivo para `admin`.",
    },
    {
        "name": "Categorías",
        "description": "Clasificación de artículos de ferretería (escritura exclusiva para `admin`).",
    },
    {
        "name": "Proveedores",
        "description": "Catálogo de proveedores comerciales.",
    },
    {
        "name": "Productos",
        "description": (
            "Gestión de productos con precios en centavos enteros, búsqueda, filtros, "
            "paginación y borrado lógico si existe historial de movimientos."
        ),
    },
    {
        "name": "Movimientos",
        "description": (
            "Entradas, salidas y ajustes atómicos de stock. Es el único mecanismo que altera "
            "las existencias y garantiza que el stock nunca sea negativo."
        ),
    },
    {
        "name": "Reportes",
        "description": "Valuación del inventario activo y alertas de productos por debajo del mínimo.",
    },
]

DESCRIPCION_OPENAPI = """
API REST profesional para gestionar el inventario de una ferretería pequeña.

### Características principales
- **Persistencia en SQLite** con `sqlite3` estándar (sin ORM), claves foráneas activas y migraciones mediante `PRAGMA user_version`.
- **Integridad de existencias**: el stock únicamente cambia a través de `POST /movimientos` dentro de una transacción `BEGIN IMMEDIATE` y nunca puede quedar negativo.
- **Precios exactos**: todos los importes se almacenan y calculan en **centavos enteros**.
- **Autenticación y roles**: JWT HS256 con caducidad de 30 minutos, contraseñas con `hashlib.scrypt` y roles `admin`, `encargado` y `lectura`.
- **Errores uniformes**: todas las respuestas de error siguen el formato `{"error": {"codigo": "...", "mensaje": "..."}}`.
"""


def crear_admin_inicial(
    ruta_bd: str | Path,
    *,
    usuario: str,
    contrasena: str,
    nombre: str = "Administrador",
    solo_si_vacio: bool = False,
) -> bool:
    """Crea un usuario con rol admin en SQLite. Devuelve True si se creó."""
    usuario_limpio = usuario.strip()
    nombre_limpio = nombre.strip()

    if not (3 <= len(usuario_limpio) <= 40) or not _PATRON_USUARIO.match(usuario_limpio):
        raise ValueError(
            "El nombre de usuario debe tener entre 3 y 40 caracteres "
            "(solo letras, números, '.', '_' o '-')."
        )
    if not (2 <= len(nombre_limpio) <= 100):
        raise ValueError("El nombre visible debe tener entre 2 y 100 caracteres.")
    if not (8 <= len(contrasena) <= 128):
        raise ValueError("La contraseña debe tener entre 8 y 128 caracteres.")

    inicializar_bd(ruta_bd)
    conexion = abrir_conexion(ruta_bd)
    try:
        with transaccion(conexion, inmediata=True):
            if solo_si_vacio:
                total = int(conexion.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0])
                if total > 0:
                    return False

            conexion.execute(
                """
                INSERT INTO usuarios (usuario, nombre, rol, hash_contrasena, activo, creado_en)
                VALUES (?, ?, 'admin', ?, 1, ?)
                """,
                (
                    usuario_limpio,
                    nombre_limpio,
                    hashear_contrasena(contrasena),
                    ahora_utc_iso(),
                ),
            )
            return True
    except sqlite3.IntegrityError as exc:
        raise ValueError(
            f"Ya existe un usuario con el identificador '{usuario_limpio}'."
        ) from exc
    finally:
        conexion.close()


def crear_app(
    ruta_bd: str | Path | None = None,
    clave_jwt: str | None = None,
    origenes_cors: list[str] | tuple[str, ...] | None = None,
    *,
    modo_demo: bool = False,
) -> FastAPI:
    """Crea e inicializa una instancia completa de la API de inventario."""
    config: Configuracion = cargar_configuracion(
        ruta_bd=ruta_bd,
        clave_jwt=clave_jwt,
        origenes_cors=origenes_cors,
        modo_demo=modo_demo,
    )
    inicializar_bd(config.ruta_bd)

    if not modo_demo:
        admin_usuario = os.environ.get("INVENTARIO_ADMIN_USUARIO", "").strip()
        admin_contrasena = os.environ.get("INVENTARIO_ADMIN_CONTRASENA", "")
        if admin_usuario and admin_contrasena:
            admin_nombre = (
                os.environ.get("INVENTARIO_ADMIN_NOMBRE", "").strip() or "Administrador"
            )
            try:
                crear_admin_inicial(
                    config.ruta_bd,
                    usuario=admin_usuario,
                    contrasena=admin_contrasena,
                    nombre=admin_nombre,
                    solo_si_vacio=True,
                )
            except ValueError as exc:
                raise ErrorConfiguracion(
                    f"No se pudo crear el administrador inicial desde variables de entorno: {exc}"
                ) from exc

    app = FastAPI(
        title="Inventario API — Ferretería",
        summary="API REST para gestión de inventario con SQLite, JWT y control de roles.",
        description=DESCRIPCION_OPENAPI.strip(),
        version=__version__,
        openapi_tags=ETIQUETAS_OPENAPI,
        license_info={
            "name": "MIT",
            "url": "https://opensource.org/licenses/MIT",
        },
        contact={
            "name": "Gaap72 — Repositorio del proyecto",
            "url": "https://github.com/Gaap72/inventario-api",
        },
    )

    def _abrir_bd() -> sqlite3.Connection:
        return abrir_conexion(config.ruta_bd)

    app.state.config = config
    app.state.abrir_bd = _abrir_bd
    app.state.limitador_login = LimitadorIntentos(
        max_intentos=config.max_intentos_login,
        ventana_segundos=config.ventana_intentos_segundos,
    )

    if config.origenes_cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(config.origenes_cors),
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    registrar_manejadores_error(app)

    app.include_router(salud.router)
    app.include_router(auth.router)
    app.include_router(usuarios.router)
    app.include_router(categorias.router)
    app.include_router(proveedores.router)
    app.include_router(productos.router)
    app.include_router(movimientos.router)
    app.include_router(reportes.router)

    return app


def crear_app_produccion() -> FastAPI:
    """Punto de entrada ASGI para uvicorn (`inventario.app:crear_app_produccion --factory`)."""
    return crear_app()
