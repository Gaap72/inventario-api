# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Configuración de la aplicación a partir de variables de entorno."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

LONGITUD_MINIMA_CLAVE = 16
RUTA_BD_DEMO = "inventario_demo.db"


class ErrorConfiguracion(RuntimeError):
    """Error lanzado cuando falta configuración obligatoria para arrancar."""


@dataclass(frozen=True)
class Configuracion:
    """Parámetros de ejecución de la API."""

    ruta_bd: str
    clave_jwt: str
    origenes_cors: tuple[str, ...]
    modo_demo: bool = False
    minutos_expiracion_jwt: int = 30
    max_intentos_login: int = 5
    ventana_intentos_segundos: int = 900  # 15 minutos


def _parsear_origenes(valor: str | None) -> tuple[str, ...]:
    if not valor:
        return ()
    return tuple(origen.strip() for origen in valor.split(",") if origen.strip())


def cargar_configuracion(
    *,
    ruta_bd: str | Path | None = None,
    clave_jwt: str | None = None,
    origenes_cors: list[str] | tuple[str, ...] | None = None,
    modo_demo: bool = False,
) -> Configuracion:
    """Construye la configuración validando la clave JWT fuera de modo demo.

    En modo demo se ignora INVENTARIO_BD para no tocar nunca la base de producción.
    """
    if ruta_bd is not None:
        ruta_resuelta = str(ruta_bd)
    elif modo_demo:
        ruta_resuelta = RUTA_BD_DEMO
    else:
        ruta_resuelta = os.environ.get("INVENTARIO_BD", "inventario.db")

    clave_resuelta = (
        clave_jwt
        if clave_jwt is not None
        else os.environ.get("INVENTARIO_CLAVE_JWT", "").strip()
    )

    if not clave_resuelta:
        if modo_demo:
            clave_resuelta = secrets.token_urlsafe(32)
        else:
            raise ErrorConfiguracion(
                "Falta la variable de entorno INVENTARIO_CLAVE_JWT. "
                "Define una clave secreta de al menos 16 caracteres o "
                "arranca en modo demostración con 'python -m inventario --demo'."
            )

    if not modo_demo and len(clave_resuelta) < LONGITUD_MINIMA_CLAVE:
        raise ErrorConfiguracion(
            f"INVENTARIO_CLAVE_JWT debe tener al menos {LONGITUD_MINIMA_CLAVE} "
            "caracteres para proteger la firma de los tokens JWT."
        )

    if origenes_cors is not None:
        origenes_resueltos = tuple(origenes_cors)
    else:
        origenes_resueltos = _parsear_origenes(
            os.environ.get("INVENTARIO_ORIGENES_CORS")
        )

    return Configuracion(
        ruta_bd=ruta_resuelta,
        clave_jwt=clave_resuelta,
        origenes_cors=origenes_resueltos,
        modo_demo=modo_demo,
    )
