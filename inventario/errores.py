# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Excepciones de dominio y formato uniforme de errores JSON."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ErrorAPI(Exception):
    """Error controlado de la API que se serializa en formato uniforme."""

    def __init__(
        self,
        codigo: str,
        mensaje: str,
        estado_http: int = 400,
        cabeceras: dict[str, str] | None = None,
    ) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.estado_http = estado_http
        self.cabeceras = cabeceras


def construir_cuerpo_error(codigo: str, mensaje: str) -> dict[str, Any]:
    """Devuelve el sobre estándar de error de la API."""
    return {"error": {"codigo": codigo, "mensaje": mensaje}}


_CODIGOS_POR_ESTADO: dict[int, str] = {
    400: "SOLICITUD_INVALIDA",
    401: "NO_AUTORIZADO",
    403: "PROHIBIDO",
    404: "NO_ENCONTRADO",
    405: "METODO_NO_PERMITIDO",
    409: "CONFLICTO",
    422: "VALIDACION",
    429: "DEMASIADOS_INTENTOS",
    500: "ERROR_INTERNO",
}

_MENSAJES_HTTP_ES: dict[int, str] = {
    404: "El recurso o la ruta solicitada no existe.",
    405: "Método HTTP no permitido para esta ruta.",
}

_DETALLES_STARLETTE_ES: dict[str, str] = {
    "Not Found": _MENSAJES_HTTP_ES[404],
    "Method Not Allowed": _MENSAJES_HTTP_ES[405],
}


def registrar_manejadores_error(app: FastAPI) -> None:
    """Registra manejadores globales para garantizar respuestas JSON uniformes."""

    @app.exception_handler(ErrorAPI)
    async def manejar_error_api(_request: Request, exc: ErrorAPI) -> JSONResponse:
        return JSONResponse(
            status_code=exc.estado_http,
            content=construir_cuerpo_error(exc.codigo, exc.mensaje),
            headers=exc.cabeceras,
        )

    @app.exception_handler(StarletteHTTPException)
    async def manejar_http_exception(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        codigo = _CODIGOS_POR_ESTADO.get(exc.status_code, "ERROR_HTTP")
        if isinstance(exc.detail, str):
            mensaje = _DETALLES_STARLETTE_ES.get(exc.detail, exc.detail)
        else:
            mensaje = _MENSAJES_HTTP_ES.get(exc.status_code, "Error en la solicitud.")
        return JSONResponse(
            status_code=exc.status_code,
            content=construir_cuerpo_error(codigo, mensaje),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def manejar_validacion(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        partes: list[str] = []
        for err in exc.errors():
            ubicacion = ".".join(
                str(elemento)
                for elemento in err.get("loc", ())
                if elemento not in ("body", "query", "path")
            )
            msg = err.get("msg", "Valor inválido")
            partes.append(f"{ubicacion}: {msg}" if ubicacion else msg)
        mensaje = "; ".join(partes) if partes else "Datos de entrada inválidos."
        return JSONResponse(
            status_code=422,
            content=construir_cuerpo_error("VALIDACION", mensaje),
        )

    @app.exception_handler(Exception)
    async def manejar_error_inesperado(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=construir_cuerpo_error(
                "ERROR_INTERNO", "Ocurrió un error interno inesperado."
            ),
        )
