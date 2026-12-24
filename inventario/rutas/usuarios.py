# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Gestión de usuarios (exclusivo para el rol admin)."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Path, Request, Response, status
from fastapi.responses import JSONResponse

from inventario.bd import transaccion
from inventario.errores import ErrorAPI
from inventario.modelos import (
    MAX_ID_ENTERO,
    RespuestaError,
    UsuarioActualizar,
    UsuarioCrear,
    UsuarioSalida,
)
from inventario.seguridad import (
    UsuarioAutenticado,
    ahora_utc_iso,
    hashear_contrasena,
    requerir_roles,
)

router = APIRouter(
    prefix="/usuarios",
    tags=["Usuarios"],
    responses={
        401: {"model": RespuestaError, "description": "No autenticado."},
        403: {"model": RespuestaError, "description": "Requiere rol admin."},
    },
)


def _fila_a_usuario(fila: sqlite3.Row) -> UsuarioSalida:
    return UsuarioSalida(
        id=int(fila["id"]),
        usuario=str(fila["usuario"]),
        nombre=str(fila["nombre"]),
        rol=str(fila["rol"]),
        activo=bool(fila["activo"]),
        creado_en=str(fila["creado_en"]),
    )


@router.get(
    "",
    response_model=list[UsuarioSalida],
    summary="Listar usuarios",
    description="Devuelve todos los usuarios registrados sin exponer contraseñas.",
)
def listar_usuarios(
    request: Request,
    _admin: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> list[UsuarioSalida]:
    conexion = request.app.state.abrir_bd()
    try:
        filas = conexion.execute(
            "SELECT id, usuario, nombre, rol, activo, creado_en FROM usuarios ORDER BY id ASC"
        ).fetchall()
    finally:
        conexion.close()
    return [_fila_a_usuario(f) for f in filas]


@router.post(
    "",
    response_model=UsuarioSalida,
    status_code=status.HTTP_201_CREATED,
    summary="Crear usuario",
    description="Registra un nuevo usuario con contraseña cifrada mediante scrypt.",
    responses={
        409: {"model": RespuestaError, "description": "El nombre de usuario ya existe."},
        422: {"model": RespuestaError, "description": "Datos inválidos."},
    },
)
def crear_usuario(
    datos: UsuarioCrear,
    request: Request,
    _admin: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> UsuarioSalida:
    creado_en = ahora_utc_iso()
    hash_pw = hashear_contrasena(datos.contrasena)

    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            cursor = conexion.execute(
                """
                INSERT INTO usuarios (usuario, nombre, rol, hash_contrasena, activo, creado_en)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (datos.usuario.strip(), datos.nombre.strip(), datos.rol, hash_pw, creado_en),
            )
            nuevo_id = int(cursor.lastrowid)
        fila = conexion.execute(
            "SELECT id, usuario, nombre, rol, activo, creado_en FROM usuarios WHERE id = ?",
            (nuevo_id,),
        ).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ErrorAPI(
            "USUARIO_DUPLICADO",
            f"Ya existe un usuario con el identificador '{datos.usuario}'.",
            estado_http=409,
        ) from exc
    finally:
        conexion.close()

    return _fila_a_usuario(fila)


@router.get(
    "/{usuario_id}",
    response_model=UsuarioSalida,
    summary="Obtener usuario por ID",
    responses={404: {"model": RespuestaError}},
)
def obtener_usuario(
    request: Request,
    usuario_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    _admin: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> UsuarioSalida:
    conexion = request.app.state.abrir_bd()
    try:
        fila = conexion.execute(
            "SELECT id, usuario, nombre, rol, activo, creado_en FROM usuarios WHERE id = ?",
            (usuario_id,),
        ).fetchone()
    finally:
        conexion.close()

    if fila is None:
        raise ErrorAPI("NO_ENCONTRADO", "El usuario solicitado no existe.", estado_http=404)
    return _fila_a_usuario(fila)


@router.patch(
    "/{usuario_id}",
    response_model=UsuarioSalida,
    summary="Actualizar usuario",
    description="Permite modificar nombre, rol, contraseña o estado activo de un usuario.",
    responses={
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "No puedes desactivar o degradar tu propia cuenta."},
    },
)
def actualizar_usuario(
    datos: UsuarioActualizar,
    request: Request,
    usuario_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    admin: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> UsuarioSalida:
    if usuario_id == admin.id:
        if datos.activo is False:
            raise ErrorAPI(
                "AUTO_BLOQUEO",
                "No puedes desactivar tu propia cuenta de administrador.",
                estado_http=409,
            )
        if datos.rol is not None and datos.rol != "admin":
            raise ErrorAPI(
                "AUTO_BLOQUEO",
                "No puedes quitarte el rol admin a tu propia cuenta.",
                estado_http=409,
            )

    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            actual = conexion.execute(
                "SELECT id, nombre, rol, hash_contrasena, activo FROM usuarios WHERE id = ?",
                (usuario_id,),
            ).fetchone()
            if actual is None:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "El usuario solicitado no existe.", estado_http=404
                )

            nuevo_nombre = datos.nombre.strip() if datos.nombre is not None else actual["nombre"]
            nuevo_rol = datos.rol if datos.rol is not None else actual["rol"]
            nuevo_hash = (
                hashear_contrasena(datos.contrasena)
                if datos.contrasena is not None
                else actual["hash_contrasena"]
            )
            nuevo_activo = int(datos.activo) if datos.activo is not None else actual["activo"]

            conexion.execute(
                """
                UPDATE usuarios
                SET nombre = ?, rol = ?, hash_contrasena = ?, activo = ?
                WHERE id = ?
                """,
                (nuevo_nombre, nuevo_rol, nuevo_hash, nuevo_activo, usuario_id),
            )
        fila = conexion.execute(
            "SELECT id, usuario, nombre, rol, activo, creado_en FROM usuarios WHERE id = ?",
            (usuario_id,),
        ).fetchone()
    finally:
        conexion.close()

    return _fila_a_usuario(fila)


@router.delete(
    "/{usuario_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar o desactivar usuario",
    description=(
        "Elimina físicamente un usuario sin movimientos registrados (204). "
        "Si tiene movimientos históricos, lo desactiva y devuelve 200."
    ),
    responses={
        200: {"model": UsuarioSalida, "description": "Usuario desactivado por tener historial."},
        204: {"description": "Usuario eliminado."},
        404: {"model": RespuestaError},
        409: {"model": RespuestaError, "description": "No puedes eliminar tu propia cuenta."},
    },
)
def eliminar_usuario(
    request: Request,
    usuario_id: int = Path(gt=0, le=MAX_ID_ENTERO),
    admin: UsuarioAutenticado = Depends(requerir_roles("admin")),
) -> Response:
    if usuario_id == admin.id:
        raise ErrorAPI(
            "AUTO_BLOQUEO",
            "No puedes eliminar tu propia cuenta de administrador.",
            estado_http=409,
        )

    conexion = request.app.state.abrir_bd()
    try:
        with transaccion(conexion, inmediata=True):
            existe = conexion.execute(
                "SELECT id FROM usuarios WHERE id = ?", (usuario_id,)
            ).fetchone()
            if existe is None:
                raise ErrorAPI(
                    "NO_ENCONTRADO", "El usuario solicitado no existe.", estado_http=404
                )

            cantidad_mov = int(
                conexion.execute(
                    "SELECT COUNT(*) FROM movimientos WHERE usuario_id = ?",
                    (usuario_id,),
                ).fetchone()[0]
            )
            if cantidad_mov == 0:
                conexion.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
                return Response(status_code=status.HTTP_204_NO_CONTENT)

            conexion.execute("UPDATE usuarios SET activo = 0 WHERE id = ?", (usuario_id,))
            fila = conexion.execute(
                "SELECT id, usuario, nombre, rol, activo, creado_en FROM usuarios WHERE id = ?",
                (usuario_id,),
            ).fetchone()
    finally:
        conexion.close()

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=_fila_a_usuario(fila).model_dump(),
    )
