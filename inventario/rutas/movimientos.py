# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Registro y consulta de movimientos de inventario en transacciones atómicas."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request, status

from inventario.bd import transaccion
from inventario.errores import ErrorAPI
from inventario.modelos import (
    MAX_ID_ENTERO,
    MAX_STOCK,
    ListaMovimientos,
    MovimientoCrear,
    MovimientoSalida,
    RespuestaError,
    TipoMovimiento,
)
from inventario.seguridad import UsuarioAutenticado, ahora_utc_iso, requerir_roles

router = APIRouter(
    prefix="/movimientos",
    tags=["Movimientos"],
    responses={
        401: {"model": RespuestaError, "description": "No autenticado."},
        403: {"model": RespuestaError, "description": "Permisos insuficientes."},
    },
)

_CONSULTA_BASE_MOVIMIENTO = """
SELECT
    m.id,
    m.producto_id,
    p.sku AS producto_sku,
    p.nombre AS producto_nombre,
    m.usuario_id,
    u.usuario AS usuario_nombre,
    m.tipo,
    m.cantidad,
    m.stock_anterior,
    m.stock_posterior,
    m.motivo,
    m.fecha_utc
FROM movimientos m
JOIN productos p ON p.id = m.producto_id
JOIN usuarios u ON u.id = m.usuario_id
"""


def _fila_a_movimiento(fila: sqlite3.Row) -> MovimientoSalida:
    return MovimientoSalida(
        id=int(fila["id"]),
        producto_id=int(fila["producto_id"]),
        producto_sku=str(fila["producto_sku"]),
        producto_nombre=str(fila["producto_nombre"]),
        usuario_id=int(fila["usuario_id"]),
        usuario_nombre=str(fila["usuario_nombre"]),
        tipo=str(fila["tipo"]),
        cantidad=int(fila["cantidad"]),
        stock_anterior=int(fila["stock_anterior"]),
        stock_posterior=int(fila["stock_posterior"]),
        motivo=str(fila["motivo"]),
        fecha_utc=str(fila["fecha_utc"]),
    )


def _normalizar_fecha_filtro(valor: str, *, es_fin: bool) -> str:
    """Normaliza una fecha YYYY-MM-DD o fecha-hora ISO-8601 a UTC estándar."""
    limpio = valor.strip()
    if len(limpio) == 10 and limpio[4] == "-" and limpio[7] == "-":
        try:
            fecha = datetime.strptime(limpio, "%Y-%m-%d").replace(tzinfo=UTC)
        except ValueError as exc:
            raise ErrorAPI(
                "SOLICITUD_INVALIDA",
                f"Formato de fecha inválido: '{valor}'. Usa YYYY-MM-DD o ISO-8601 UTC.",
                estado_http=400,
            ) from exc
        if es_fin:
            return fecha.strftime("%Y-%m-%dT23:59:59Z")
        return fecha.strftime("%Y-%m-%dT00:00:00Z")

    try:
        dt = datetime.fromisoformat(limpio.replace("Z", "+00:00"))
        # Pasar a UTC una fecha extrema puede salirse de los años 1 a 9999 (OverflowError)
        dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise ErrorAPI(
            "SOLICITUD_INVALIDA",
            f"Formato de fecha inválido: '{valor}'. Usa YYYY-MM-DD o ISO-8601 UTC.",
            estado_http=400,
        ) from exc

    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


@router.post(
    "",
    response_model=MovimientoSalida,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar movimiento de inventario",
    description=(
        "Única vía para modificar el stock de un producto. Se ejecuta en una transacción "
        "`BEGIN IMMEDIATE` y rechaza con 409 cualquier operación que deje el stock negativo."
    ),
    responses={
        404: {"model": RespuestaError, "description": "Producto no encontrado."},
        409: {
            "model": RespuestaError,
            "description": "Stock insuficiente o producto desactivado.",
        },
        422: {"model": RespuestaError, "description": "Datos de movimiento inválidos."},
    },
)
def crear_movimiento(
    datos: MovimientoCrear,
    request: Request,
    usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> MovimientoSalida:
    if datos.tipo in ("entrada", "salida") and datos.cantidad <= 0:
        raise ErrorAPI(
            "VALIDACION",
            f"La cantidad para un movimiento de tipo '{datos.tipo}' debe ser mayor que cero.",
            estado_http=422,
        )
    if datos.tipo == "ajuste" and datos.cantidad == 0:
        raise ErrorAPI(
            "VALIDACION",
            "La cantidad de un ajuste debe ser distinta de cero (positiva o negativa).",
            estado_http=422,
        )

    delta = -datos.cantidad if datos.tipo == "salida" else datos.cantidad
    fecha_utc = ahora_utc_iso()

    conexion = request.app.state.abrir_bd()
    try:
        # BEGIN IMMEDIATE serializa escrituras concurrentes y evita stock negativo
        with transaccion(conexion, inmediata=True):
            producto = conexion.execute(
                "SELECT id, nombre, stock, activo FROM productos WHERE id = ?",
                (datos.producto_id,),
            ).fetchone()
            if producto is None:
                raise ErrorAPI(
                    "NO_ENCONTRADO",
                    f"El producto con id {datos.producto_id} no existe.",
                    estado_http=404,
                )
            if not bool(producto["activo"]):
                raise ErrorAPI(
                    "PRODUCTO_INACTIVO",
                    "No se pueden registrar movimientos para un producto desactivado.",
                    estado_http=409,
                )

            stock_anterior = int(producto["stock"])
            stock_posterior = stock_anterior + delta
            if stock_posterior < 0:
                raise ErrorAPI(
                    "STOCK_INSUFICIENTE",
                    (
                        f"Stock insuficiente para '{producto['nombre']}': "
                        f"disponible {stock_anterior}, se intentó descontar {abs(delta)}."
                    ),
                    estado_http=409,
                )
            if stock_posterior > MAX_STOCK:
                raise ErrorAPI(
                    "VALIDACION",
                    f"El stock resultante ({stock_posterior}) supera el máximo permitido ({MAX_STOCK}).",
                    estado_http=422,
                )

            conexion.execute(
                "UPDATE productos SET stock = ?, actualizado_en = ? WHERE id = ?",
                (stock_posterior, fecha_utc, datos.producto_id),
            )
            cursor = conexion.execute(
                """
                INSERT INTO movimientos (
                    producto_id, usuario_id, tipo, cantidad,
                    stock_anterior, stock_posterior, motivo, fecha_utc
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datos.producto_id,
                    usuario.id,
                    datos.tipo,
                    datos.cantidad,
                    stock_anterior,
                    stock_posterior,
                    datos.motivo,
                    fecha_utc,
                ),
            )
            nuevo_id = int(cursor.lastrowid)

        fila = conexion.execute(
            f"{_CONSULTA_BASE_MOVIMIENTO} WHERE m.id = ?",
            (nuevo_id,),
        ).fetchone()
    finally:
        conexion.close()

    return _fila_a_movimiento(fila)


@router.get(
    "",
    response_model=ListaMovimientos,
    summary="Listar movimientos de inventario",
    description="Permite filtrar el historial por producto, tipo de movimiento y rango de fechas UTC.",
    responses={400: {"model": RespuestaError, "description": "Rango o formato de fechas inválido."}},
)
def listar_movimientos(
    request: Request,
    producto_id: int | None = Query(
        default=None, gt=0, le=MAX_ID_ENTERO, description="Filtra por ID de producto."
    ),
    tipo: TipoMovimiento | None = Query(
        default=None, description="Filtra por tipo: entrada, salida o ajuste."
    ),
    desde: str | None = Query(
        default=None,
        description="Fecha/hora inicial UTC inclusive (YYYY-MM-DD o ISO-8601).",
    ),
    hasta: str | None = Query(
        default=None,
        description="Fecha/hora final UTC inclusive (YYYY-MM-DD o ISO-8601).",
    ),
    limite: int = Query(default=50, ge=1, le=200, description="Máximo de registros por página."),
    desplazamiento: int = Query(
        default=0, ge=0, le=MAX_ID_ENTERO, description="Registros a omitir."
    ),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> ListaMovimientos:
    condiciones: list[str] = []
    parametros: list[object] = []

    desde_norm = _normalizar_fecha_filtro(desde, es_fin=False) if desde else None
    hasta_norm = _normalizar_fecha_filtro(hasta, es_fin=True) if hasta else None

    if desde_norm and hasta_norm and desde_norm > hasta_norm:
        raise ErrorAPI(
            "SOLICITUD_INVALIDA",
            "El parámetro 'desde' no puede ser posterior a 'hasta'.",
            estado_http=400,
        )

    if producto_id is not None:
        condiciones.append("m.producto_id = ?")
        parametros.append(producto_id)
    if tipo is not None:
        condiciones.append("m.tipo = ?")
        parametros.append(tipo)
    if desde_norm is not None:
        condiciones.append("m.fecha_utc >= ?")
        parametros.append(desde_norm)
    if hasta_norm is not None:
        condiciones.append("m.fecha_utc <= ?")
        parametros.append(hasta_norm)

    clausula_where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""

    conexion = request.app.state.abrir_bd()
    try:
        total = int(
            conexion.execute(
                f"SELECT COUNT(*) FROM movimientos m{clausula_where}",
                parametros,
            ).fetchone()[0]
        )
        filas = conexion.execute(
            f"{_CONSULTA_BASE_MOVIMIENTO}{clausula_where} "
            "ORDER BY m.fecha_utc DESC, m.id DESC LIMIT ? OFFSET ?",
            [*parametros, limite, desplazamiento],
        ).fetchall()
    finally:
        conexion.close()

    return ListaMovimientos(
        elementos=[_fila_a_movimiento(f) for f in filas],
        total=total,
        limite=limite,
        desplazamiento=desplazamiento,
    )
