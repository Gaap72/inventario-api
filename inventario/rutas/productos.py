# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""CRUD de productos con búsqueda, filtros, ordenación, paginación y borrado lógico."""

from __future__ import annotations

import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from fastapi.responses import JSONResponse

from inventario.bd import transaccion
from inventario.errores import ErrorAPI
from inventario.modelos import (
    MAX_ID_ENTERO,
    ListaProductos,
    ProductoActualizar,
    ProductoCrear,
    ProductoSalida,
    RespuestaBorradoProducto,
    RespuestaError,
)
from inventario.seguridad import UsuarioAutenticado, ahora_utc_iso, requerir_roles

router = APIRouter(
    prefix="/productos",
    tags=["Productos"],
    responses={
        401: {"model": RespuestaError, "description": "No autenticado."},
        403: {"model": RespuestaError, "description": "Permisos insuficientes."},
    },
)

OrdenProducto = Literal[
    "nombre",
    "-nombre",
    "precio",
    "-precio",
    "stock",
    "-stock",
    "sku",
    "-sku",
    "id",
    "-id",
]

_CLAUSULAS_ORDEN: dict[str, str] = {
    "nombre": "p.nombre COLLATE NOCASE ASC, p.id ASC",
    "-nombre": "p.nombre COLLATE NOCASE DESC, p.id DESC",
    "precio": "p.precio_centavos ASC, p.id ASC",
    "-precio": "p.precio_centavos DESC, p.id DESC",
    "stock": "p.stock ASC, p.id ASC",
    "-stock": "p.stock DESC, p.id DESC",
    "sku": "p.sku COLLATE NOCASE ASC, p.id ASC",
    "-sku": "p.sku COLLATE NOCASE DESC, p.id DESC",
    "id": "p.id ASC",
    "-id": "p.id DESC",
}

_CONSULTA_BASE_PRODUCTO = """
SELECT
    p.id,
    p.sku,
    p.nombre,
    p.descripcion,
    p.categoria_id,
    c.nombre AS categoria_nombre,
    p.proveedor_id,
    pr.nombre AS proveedor_nombre,
    p.precio_centavos,
    p.stock,
    p.stock_minimo,
    p.activo,
    p.creado_en,
    p.actualizado_en
FROM productos p
JOIN categorias c ON c.id = p.categoria_id
LEFT JOIN proveedores pr ON pr.id = p.proveedor_id
"""


def _fila_a_producto(fila: sqlite3.Row) -> ProductoSalida:
    return ProductoSalida(
        id=int(fila["id"]),
        sku=str(fila["sku"]),
        nombre=str(fila["nombre"]),
        descripcion=str(fila["descripcion"]),
        categoria_id=int(fila["categoria_id"]),
        categoria_nombre=str(fila["categoria_nombre"]),
        proveedor_id=int(fila["proveedor_id"]) if fila["proveedor_id"] is not None else None,
        proveedor_nombre=(
            str(fila["proveedor_nombre"]) if fila["proveedor_nombre"] is not None else None
        ),
        precio_centavos=int(fila["precio_centavos"]),
        stock=int(fila["stock"]),
        stock_minimo=int(fila["stock_minimo"]),
        activo=bool(fila["activo"]),
        creado_en=str(fila["creado_en"]),
        actualizado_en=str(fila["actualizado_en"]),
    )


def _obtener_producto_fila(
    conexion: sqlite3.Connection, producto_id: int
) -> sqlite3.Row | None:
    return conexion.execute(
        f"{_CONSULTA_BASE_PRODUCTO} WHERE p.id = ?",
        (producto_id,),
    ).fetchone()


def _escapar_like(texto: str) -> str:
    """Escapa los comodines de SQL LIKE ('%', '_' y '\\') para búsquedas literales."""
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _validar_referencias(
    conexion: sqlite3.Connection, categoria_id: int, proveedor_id: int | None
) -> None:
    cat = conexion.execute(
        "SELECT id FROM categorias WHERE id = ?", (categoria_id,)
    ).fetchone()
    if cat is None:
        raise ErrorAPI(
            "NO_ENCONTRADO",
            f"La categoría con id {categoria_id} no existe.",
            estado_http=404,
        )
    if proveedor_id is not None:
        prov = conexion.execute(
            "SELECT id FROM proveedores WHERE id = ?", (proveedor_id,)
        ).fetchone()
        if prov is None:
            raise ErrorAPI(
                "NO_ENCONTRADO",
                f"El proveedor con id {proveedor_id} no existe.",
                estado_http=404,
            )


@router.get(
    "",
    response_model=ListaProductos,
    summary="Listar y buscar productos",
    description=(
        "Devuelve productos paginados con búsqueda por texto (SKU, nombre o descripción), "
        "filtros por categoría, proveedor, estado y bajo mínimo (`stock < stock_minimo`), "
        "y ordenación configurable."
    ),
)
def listar_productos(
    request: Request,
    limite: int = Query(
        default=20, ge=1, le=100, description="Cantidad máxima de productos por página (1 a 100)."
    ),
    desplazamiento: int = Query(
        default=0,
        ge=0,
        le=MAX_ID_ENTERO,
        description="Número de registros a omitir para paginación.",
    ),
    buscar: str | None = Query(
        default=None,
        min_length=1,
        max_length=100,
        description="Texto a buscar en SKU, nombre o descripción.",
    ),
    categoria_id: int | None = Query(
        default=None,
        gt=0,
        le=MAX_ID_ENTERO,
        description="Filtra por identificador de categoría.",
    ),
    proveedor_id: int | None = Query(
        default=None,
        gt=0,
        le=MAX_ID_ENTERO,
        description="Filtra por identificador de proveedor.",
    ),
    bajo_minimo: bool | None = Query(
        default=None,
        description="Si es true, devuelve solo productos con stock < stock_minimo.",
    ),
    activo: bool | None = Query(
        default=True,
        description="Filtra por estado activo (true por defecto). Usa incluir_inactivos=true para ver todos.",
    ),
    incluir_inactivos: bool = Query(
        default=False,
        description="Si es true, incluye productos activos e inactivos ignorando el filtro activo.",
    ),
    orden: OrdenProducto = Query(
        default="nombre",
        description="Campo de ordenación (prefijo '-' para descendente).",
    ),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> ListaProductos:
    condiciones: list[str] = []
    parametros: list[object] = []

    if not incluir_inactivos and activo is not None:
        condiciones.append("p.activo = ?")
        parametros.append(1 if activo else 0)

    if buscar:
        termino = buscar.strip()
        if termino:
            patron = f"%{_escapar_like(termino)}%"
            condiciones.append(
                "(p.sku LIKE ? ESCAPE '\\' OR p.nombre LIKE ? ESCAPE '\\' "
                "OR p.descripcion LIKE ? ESCAPE '\\')"
            )
            parametros.extend([patron, patron, patron])

    if categoria_id is not None:
        condiciones.append("p.categoria_id = ?")
        parametros.append(categoria_id)

    if proveedor_id is not None:
        condiciones.append("p.proveedor_id = ?")
        parametros.append(proveedor_id)

    if bajo_minimo is True:
        condiciones.append("p.stock < p.stock_minimo")
    elif bajo_minimo is False:
        condiciones.append("p.stock >= p.stock_minimo")

    clausula_where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""
    clausula_order = _CLAUSULAS_ORDEN[orden]

    conexion = request.app.state.abrir_bd()
    try:
        total = int(
            conexion.execute(
                f"SELECT COUNT(*) FROM productos p{clausula_where}",
                parametros,
            ).fetchone()[0]
        )
        filas = conexion.execute(
            f"{_CONSULTA_BASE_PRODUCTO}{clausula_where} "
            f"ORDER BY {clausula_order} LIMIT ? OFFSET ?",
            [*parametros, limite, desplazamiento],
        ).fetchall()
    finally:
        conexion.close()

    return ListaProductos(
        elementos=[_fila_a_producto(f) for f in filas],
        total=total,
        limite=limite,
        desplazamiento=desplazamiento,
    )


@router.get(
    "/{producto_id}",
    response_model=ProductoSalida,
    summary="Obtener producto por ID",
    responses={404: {"model": RespuestaError}},
)
def obtener_producto(
    request: Request,
    producto_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> ProductoSalida:
    conexion = request.app.state.abrir_bd()
    try:
        fila = _obtener_producto_fila(conexion, producto_id)
    finally:
        conexion.close()

    if fila is None:
        raise ErrorAPI("NO_ENCONTRADO", "El producto solicitado no existe.", estado_http=404)
    return _fila_a_producto(fila)


@router.post(
    "",
    response_model=ProductoSalida,
    status_code=status.HTTP_201_CREATED,
    summary="Crear producto",
    description=(
        "Da de alta un producto con stock inicial en 0. "
        "Para cargar existencias iniciales, registra un movimiento de tipo 'entrada'."
    ),
    responses={
        404: {"model": RespuestaError, "description": "Categoría o proveedor no encontrado."},
        409: {"model": RespuestaError, "description": "SKU duplicado."},
        422: {"model": RespuestaError, "description": "Datos inválidos."},
    },
)
def crear_producto(
    datos: ProductoCrear,
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> ProductoSalida:
    ahora = ahora_utc_iso()
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            _validar_referencias(conexion, datos.categoria_id, datos.proveedor_id)
            cursor = conexion.execute(
                """
                INSERT INTO productos (
                    sku, nombre, descripcion, categoria_id, proveedor_id,
                    precio_centavos, stock, stock_minimo, activo, creado_en, actualizado_en
                )
                VALUES (?, ?, ?, ?, ?, ?, 0, ?, 1, ?, ?)
                """,
                (
                    datos.sku,
                    datos.nombre,
                    datos.descripcion,
                    datos.categoria_id,
                    datos.proveedor_id,
                    datos.precio_centavos,
                    datos.stock_minimo,
                    ahora,
                    ahora,
                ),
            )
            nuevo_id = int(cursor.lastrowid)
        fila = _obtener_producto_fila(conexion, nuevo_id)
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "SKU_DUPLICADO",
            f"Ya existe un producto con el SKU '{datos.sku}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_producto(fila)


@router.patch(
    "/{producto_id}",
    response_model=ProductoSalida,
    summary="Actualizar producto parcialmente",
    description=(
        "Modifica los metadatos del producto. El campo `stock` no se acepta aquí: "
        "las existencias solo cambian mediante POST /movimientos."
    ),
    responses={
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "SKU duplicado."},
        422: {"model": RespuestaError},
    },
)
def actualizar_producto(
    datos: ProductoActualizar,
    request: Request,
    producto_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> ProductoSalida:
    ahora = ahora_utc_iso()
    campos_enviados = datos.model_fields_set

    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            actual = conexion.execute(
                """
                SELECT sku, nombre, descripcion, categoria_id, proveedor_id,
                       precio_centavos, stock_minimo, activo
                FROM productos
                WHERE id = ?
                """,
                (producto_id,),
            ).fetchone()
            if actual is None:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "El producto solicitado no existe.", estado_http=404
                )

            nuevo_sku = datos.sku if "sku" in campos_enviados and datos.sku is not None else actual["sku"]
            nuevo_nombre = (
                datos.nombre
                if "nombre" in campos_enviados and datos.nombre is not None
                else actual["nombre"]
            )
            nueva_desc = (
                datos.descripcion
                if "descripcion" in campos_enviados and datos.descripcion is not None
                else actual["descripcion"]
            )
            nueva_cat = (
                datos.categoria_id
                if "categoria_id" in campos_enviados and datos.categoria_id is not None
                else int(actual["categoria_id"])
            )
            nuevo_prov = (
                datos.proveedor_id
                if "proveedor_id" in campos_enviados
                else actual["proveedor_id"]
            )
            nuevo_precio = (
                datos.precio_centavos
                if "precio_centavos" in campos_enviados and datos.precio_centavos is not None
                else int(actual["precio_centavos"])
            )
            nuevo_minimo = (
                datos.stock_minimo
                if "stock_minimo" in campos_enviados and datos.stock_minimo is not None
                else int(actual["stock_minimo"])
            )
            nuevo_activo = (
                int(datos.activo)
                if "activo" in campos_enviados and datos.activo is not None
                else int(actual["activo"])
            )

            _validar_referencias(conexion, nueva_cat, nuevo_prov)

            conexion.execute(
                """
                UPDATE productos
                SET sku = ?, nombre = ?, descripcion = ?, categoria_id = ?,
                    proveedor_id = ?, precio_centavos = ?, stock_minimo = ?,
                    activo = ?, actualizado_en = ?
                WHERE id = ?
                """,
                (
                    nuevo_sku,
                    nuevo_nombre,
                    nueva_desc,
                    nueva_cat,
                    nuevo_prov,
                    nuevo_precio,
                    nuevo_minimo,
                    nuevo_activo,
                    ahora,
                    producto_id,
                ),
            )
        fila = _obtener_producto_fila(conexion, producto_id)
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "SKU_DUPLICADO",
            f"Ya existe un producto con el SKU '{datos.sku}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_producto(fila)


@router.delete(
    "/{producto_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar o desactivar producto",
    description=(
        "Si el producto no tiene movimientos registrados, se elimina definitivamente (204). "
        "Si tiene movimientos en el historial, se desactiva (`activo=false`) y se devuelve 200 "
        "sin borrar el historial."
    ),
    responses={
        200: {
            "model": RespuestaBorradoProducto,
            "description": "Producto desactivado porque posee movimientos registrados.",
        },
        204: {"description": "Producto eliminado definitivamente."},
        404: {"model": RespuestaError},
    },
)
def eliminar_producto(
    request: Request,
    producto_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> Response:
    ahora = ahora_utc_iso()
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            existe = conexion.execute(
                "SELECT id FROM productos WHERE id = ?", (producto_id,)
            ).fetchone()
            if existe is None:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "El producto solicitado no existe.", estado_http=404
                )

            cantidad_mov = int(
                conexion.execute(
                    "SELECT COUNT(*) FROM movimientos WHERE producto_id = ?",
                    (producto_id,),
                ).fetchone()[0]
            )
            if cantidad_mov == 0:
                conexion.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
                return Response(status_code=status.HTTP_204_NO_CONTENT)

            conexion.execute(
                "UPDATE productos SET activo = 0, actualizado_en = ? WHERE id = ?",
                (ahora, producto_id),
            )
            fila = _obtener_producto_fila(conexion, producto_id)
    finally:
        conexion.close()

    respuesta = RespuestaBorradoProducto(
        desactivado=True,
        mensaje=(
            "El producto tiene movimientos registrados y fue desactivado "
            "para conservar el historial."
        ),
        producto=_fila_a_producto(fila),
    )
    return JSONResponse(status_code=status.HTTP_200_OK, content=respuesta.model_dump())
