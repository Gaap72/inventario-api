# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""CRUD de categorías de productos."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Path, Request, Response, status

from inventario.bd import transaccion
from inventario.errores import ErrorAPI
from inventario.modelos import (
    MAX_ID_ENTERO,
    CategoriaEntrada,
    CategoriaSalida,
    RespuestaError,
)
from inventario.seguridad import UsuarioAutenticado, requerir_roles

router = APIRouter(
    prefix="/categorias",
    tags=["Categorías"],
    responses={
        401: {"model": RespuestaError, "description": "No autenticado."},
        403: {"model": RespuestaError, "description": "Permisos insuficientes."},
    },
)


def _fila_a_categoria(fila: sqlite3.Row) -> CategoriaSalida:
    return CategoriaSalida(
        id=int(fila["id"]),
        nombre=str(fila["nombre"]),
        descripcion=str(fila["descripcion"]),
    )


@router.get(
    "",
    response_model=list[CategoriaSalida],
    summary="Listar categorías",
)
def listar_categorias(
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> list[CategoriaSalida]:
    conexion = request.app.state.abrir_bd()
    try:
        filas = conexion.execute(
            "SELECT id, nombre, descripcion FROM categorias ORDER BY nombre COLLATE NOCASE ASC"
        ).fetchall()
    finally:
        conexion.close()
    return [_fila_a_categoria(f) for f in filas]


@router.get(
    "/{categoria_id}",
    response_model=CategoriaSalida,
    summary="Obtener categoría por ID",
    responses={404: {"model": RespuestaError}},
)
def obtener_categoria(
    request: Request,
    categoria_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin", "encargado", "lectura")),
) -> CategoriaSalida:
    conexion = request.app.state.abrir_bd()
    try:
        fila = conexion.execute(
            "SELECT id, nombre, descripcion FROM categorias WHERE id = ?",
            (categoria_id,),
        ).fetchone()
    finally:
        conexion.close()

    if fila is None:
        raise ErrorAPI("NO_ENCONTRADO", "La categoría solicitada no existe.", estado_http=404)
    return _fila_a_categoria(fila)


@router.post(
    "",
    response_model=CategoriaSalida,
    status_code=status.HTTP_201_CREATED,
    summary="Crear categoría",
    responses={409: {"model": RespuestaError, "description": "Nombre de categoría duplicado."}},
)
def crear_categoria(
    datos: CategoriaEntrada,
    request: Request,
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> CategoriaSalida:
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                "INSERT INTO categorias (nombre, descripcion) VALUES (?, ?)",
                (datos.nombre, datos.descripcion),
            )
            nuevo_id = int(cursor.lastrowid)
        fila = conexion.execute(
            "SELECT id, nombre, descripcion FROM categorias WHERE id = ?",
            (nuevo_id,),
        ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "CATEGORIA_DUPLICADA",
            f"Ya existe una categoría con el nombre '{datos.nombre}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_categoria(fila)


@router.put(
    "/{categoria_id}",
    response_model=CategoriaSalida,
    summary="Actualizar categoría",
    responses={
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "Nombre de categoría duplicado."},
    },
)
def actualizar_categoria(
    datos: CategoriaEntrada,
    request: Request,
    categoria_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> CategoriaSalida:
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                "UPDATE categorias SET nombre = ?, descripcion = ? WHERE id = ?",
                (datos.nombre, datos.descripcion, categoria_id),
            )
            if cursor.rowcount == 0:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "La categoría solicitada no existe.", estado_http=404
                )
        fila = conexion.execute(
            "SELECT id, nombre, descripcion FROM categorias WHERE id = ?",
            (categoria_id,),
        ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "CATEGORIA_DUPLICADA",
            f"Ya existe una categoría con el nombre '{datos.nombre}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_categoria(fila)


@router.delete(
    "/{categoria_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar categoría",
    description="Elimina una categoría si no tiene productos asociados.",
    responses={
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "La categoría tiene productos asociados."},
    },
)
def eliminar_categoria(
    request: Request,
    categoria_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _usuario: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> Response:
    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                "DELETE FROM categorias WHERE id = ?", (categoria_id,)
            )
            if cursor.rowcount == 0:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "La categoría solicitada no existe.", estado_http=404
                )
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "CATEGORIA_EN_USO",
            "No se puede eliminar la categoría porque tiene productos asociados.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
