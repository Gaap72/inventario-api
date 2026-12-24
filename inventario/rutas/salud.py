# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Endpoint de comprobación de salud del servicio."""

from __future__ import annotations

from fastapi import APIRouter, Request

from inventario import __version__
from inventario.modelos import RespuestaSalud

router = APIRouter(tags=["Salud"])


@router.get(
    "/salud",
    response_model=RespuestaSalud,
    summary="Verificar estado del servicio",
    description="Comprueba que la API responde y que la base SQLite está accesible.",
)
def obtener_salud(request: Request) -> RespuestaSalud:
    conexion = request.app.state.abrir_bd()
    try:
        conexion.execute("SELECT 1").fetchone()
        version_esquema = int(conexion.execute("PRAGMA user_version").fetchone()[0])
    finally:
        conexion.close()

    return RespuestaSalud(
        estado="ok",
        version=__version__,
        base_datos="ok",
        esquema_version=version_esquema,
    )
