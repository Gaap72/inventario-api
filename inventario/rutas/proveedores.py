# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""CRUD de proveedores."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Path, Request, Response, status

from inventario.bd import transaccion
from inventario.errores import ErrorAPI
from inventario.modelos import (
    MAX_ID_ENTERO,
    ProveedorEntrada,
    ProveedorSalida,
    RespuestaError,
)
from inventario.seguridad import UsuarioAutenticado, requerir_roles

router = APIRouter(
    prefix="/proveedores",
    tags=["Proveedores"],
    responses={
        401: {"model": RespuestaError, "description": "No autenticado."},
        403: {"model": RespuestaError, "description": "Permisos insuficientes."},
    },
)


def _fila_a_proveedor(fila: sqlite3.Row) -> ProveedorSalida:
    return ProveedorSalida(
        id=int(fila["id"]),
        nombre=str(fila["nombre"]),
        contacto=str(fila["contacto"]),
        telefono=str(fila["telefono"]),
        notas=str(fila["notas"]),
    )


@router.get(
    "",
    response_model=list[ProveedorSalida],
    summary="Listar proveedores",
)
def listar_proveedores(
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> list[ProveedorSalida]:
    conexion = request.app.state.abrir_bd()
    try:
        filas = conexion.execute(
            "SELECT id, nombre, contacto, telefono, notas FROM proveedores ORDER BY nombre COLLATE NOCASE ASC"
        ).fetchall()
    finally:
        conexion.close()
    return [_fila_a_proveedor(f) for f in filas]


@router.get(
    "/{proveedor_id}",
    response_model=ProveedorSalida,
    summary="Obtener proveedor por ID",
    responses={404: {"model": RespuestaError}},
)
def obtener_proveedor(
    request: Request,
    proveedor_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> ProveedorSalida:
    conexion = request.app.state.abrir_bd()
    try:
        fila = conexion.execute(
            "SELECT id, nombre, contacto, telefono, notas FROM proveedores WHERE id = ?",
            (proveedor_id,),
        ).fetchone()
    finally:
        conexion.close()

    if fila is None:
        raise ErrorAPI("NO_ENCONTRADO", "El proveedor solicitado no existe.", estado_http=404)
    return _fila_a_proveedor(fila)


@router.post(
    "",
    response_model=ProveedorSalida,
    status_code=status.HTTP_201_CREATED,
    summary="Crear proveedor",
    responses={409: {"model": RespuestaError, "description": "Nombre de proveedor duplicado."}},
)
def crear_proveedor(
    datos: ProveedorEntrada,
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> ProveedorSalida:
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                """
                INSERT INTO proveedores (nombre, contacto, telefono, notas)
                VALUES (?, ?, ?, ?)
                """,
                (datos.nombre, datos.contacto, datos.telefono, datos.notas),
            )
            nuevo_id = int(cursor.lastrowid)
        fila = conexion.execute(
            "SELECT id, nombre, contacto, telefono, notas FROM proveedores WHERE id = ?",
            (nuevo_id,),
        ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "PROVEEDOR_DUPLICADO",
            f"Ya existe un proveedor con el nombre '{datos.nombre}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_proveedor(fila)


@router.put(
    "/{proveedor_id}",
    response_model=ProveedorSalida,
    summary="Actualizar proveedor",
    responses={
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "Nombre de proveedor duplicado."},
    },
)
def actualizar_proveedor(
    datos: ProveedorEntrada,
    request: Request,
    proveedor_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> ProveedorSalida:
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                """
                UPDATE proveedores
                SET nombre = ?, contacto = ?, telefono = ?, notas = ?
                WHERE id = ?
                """,
                (datos.nombre, datos.contacto, datos.telefono, datos.notas, proveedor_id),
            )
            if cursor.rowcount == 0:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "El proveedor solicitado no existe.", estado_http=404
                )
        fila = conexion.execute(
            "SELECT id, nombre, contacto, telefono, notas FROM proveedores WHERE id = ?",
            (proveedor_id,),
        ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "PROVEEDOR_DUPLICADO",
            f"Ya existe un proveedor con el nombre '{datos.nombre}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_proveedor(fila)


@router.delete(
    "/{proveedor_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar proveedor",
    description="Elimina un proveedor si no tiene productos asociados.",
    responses={
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "El proveedor tiene productos asociados."},
    },
)
def eliminar_proveedor(
    request: Request,
    proveedor_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado")),
) -> Response:
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                "DELETE FROM proveedores WHERE id = ?", (proveedor_id,)
            )
            if cursor.rowcount == 0:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "El proveedor solicitado no existe.", estado_http=404
                )
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "PROVEEDOR_EN_USO",
            "No se puede eliminar el proveedor porque tiene productos asociados.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
