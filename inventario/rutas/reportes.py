# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Reportes analíticos de inventario."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from inventario.modelos import (
    ProductoBajoMinimo,
    ReporteBajoMinimo,
    ReporteValorInventario,
    RespuestaError,
    ValorPorCategoria,
)
from inventario.seguridad import UsuarioAutenticado, requerir_roles

router = APIRouter(
    prefix="/reportes",
    tags=["Reportes"],
    responses={
        401: {"model": RespuestaError, "description": "No autenticado."},
        403: {"model": RespuestaError, "description": "Permisos insuficientes."},
    },
)


@router.get(
    "/valor-inventario",
    response_model=ReporteValorInventario,
    summary="Calcular valor del inventario",
    description=(
        "Suma el valor exacto en centavos enteros (`stock * precio_centavos`) de todos los "
        "productos activos, tanto a nivel global como desglosado por categoría."
    ),
)
def reporte_valor_inventario(
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> ReporteValorInventario:
    conexion = request.app.state.abrir_bd()
    try:
        filas = conexion.execute(
            """
            SELECT
                c.id AS categoria_id,
                c.nombre AS categoria_nombre,
                COUNT(p.id) AS total_productos,
                COALESCE(SUM(p.stock), 0) AS total_unidades,
                COALESCE(SUM(p.stock * p.precio_centavos), 0) AS valor_centavos
            FROM categorias c
            JOIN productos p ON p.categoria_id = c.id AND p.activo = 1
            GROUP BY c.id, c.nombre
            ORDER BY valor_centavos DESC, c.nombre COLLATE NOCASE ASC
            """
        ).fetchall()
    finally:
        conexion.close()

    por_categoria = [
        ValorPorCategoria(
            categoria_id=int(f["categoria_id"]),
            categoria_nombre=str(f["categoria_nombre"]),
            total_productos=int(f["total_productos"]),
            total_unidades=int(f["total_unidades"]),
            valor_centavos=int(f["valor_centavos"]),
        )
        for f in filas
    ]

    return ReporteValorInventario(
        valor_total_centavos=sum(item.valor_centavos for item in por_categoria),
        total_productos_activos=sum(item.total_productos for item in por_categoria),
        total_unidades=sum(item.total_unidades for item in por_categoria),
        por_categoria=por_categoria,
    )


@router.get(
    "/bajo-minimo",
    response_model=ReporteBajoMinimo,
    summary="Listar productos por debajo del stock mínimo",
    description=(
        "Devuelve los productos activos cuyo `stock` es estrictamente menor que `stock_minimo`, "
        "ordenados por mayor faltante."
    ),
)
def reporte_bajo_minimo(
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> ReporteBajoMinimo:
    conexion = request.app.state.abrir_bd()
    try:
        filas = conexion.execute(
            """
            SELECT
                p.id,
                p.sku,
                p.nombre,
                c.nombre AS categoria_nombre,
                pr.nombre AS proveedor_nombre,
                p.stock,
                p.stock_minimo,
                (p.stock_minimo - p.stock) AS faltante,
                p.precio_centavos
            FROM productos p
            JOIN categorias c ON c.id = p.categoria_id
            LEFT JOIN proveedores pr ON pr.id = p.proveedor_id
            WHERE p.activo = 1 AND p.stock < p.stock_minimo
            ORDER BY faltante DESC, p.nombre COLLATE NOCASE ASC
            """
        ).fetchall()
    finally:
        conexion.close()

    productos = [
        ProductoBajoMinimo(
            id=int(f["id"]),
            sku=str(f["sku"]),
            nombre=str(f["nombre"]),
            categoria_nombre=str(f["categoria_nombre"]),
            proveedor_nombre=(
                str(f["proveedor_nombre"]) if f["proveedor_nombre"] is not None else None
            ),
            stock=int(f["stock"]),
            stock_minimo=int(f["stock_minimo"]),
            faltante=int(f["faltante"]),
            precio_centavos=int(f["precio_centavos"]),
        )
        for f in filas
    ]
    return ReporteBajoMinimo(total=len(productos), productos=productos)
