# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Endpoints de autenticación OAuth2/JWT."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm

from inventario.errores import ErrorAPI
from inventario.modelos import RespuestaError, RespuestaToken, UsuarioSalida
from inventario.seguridad import (
    HASH_FICTICIO,
    UsuarioAutenticado,
    crear_token_acceso,
    obtener_usuario_actual,
    verificar_contrasena,
)

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post(
    "/token",
    response_model=RespuestaToken,
    summary="Obtener token JWT de acceso",
    description=(
        "Autentica mediante formulario OAuth2 (`username` y `password`) y devuelve un "
        "token JWT HS256 válido por 30 minutos. Limita a 5 intentos fallidos en 15 minutos."
    ),
    responses={
        401: {"model": RespuestaError, "description": "Credenciales inválidas o cuenta inactiva."},
        429: {"model": RespuestaError, "description": "Demasiados intentos fallidos."},
    },
)
def iniciar_sesion(
    request: Request,
    formulario: OAuth2PasswordRequestForm = Depends(),
) -> RespuestaToken:
    limitador = request.app.state.limitador_login
    usuario_entrada = formulario.username.strip()

    if limitador.esta_bloqueado(usuario_entrada):
        raise ErrorAPI(
            "DEMASIADOS_INTENTOS",
            "Demasiados intentos fallidos de inicio de sesión. Espera 15 minutos antes de volver a intentarlo.",
            estado_http=429,
        )

    conexion = request.app.state.abrir_bd()
    try:
        fila = conexion.execute(
            """
            SELECT id, usuario, nombre, rol, hash_contrasena, activo
            FROM usuarios
            WHERE usuario = ?
            """,
            (usuario_entrada,),
        ).fetchone()
    finally:
        conexion.close()

    hash_objetivo = str(fila["hash_contrasena"]) if fila is not None else HASH_FICTICIO
    contrasena_valida = verificar_contrasena(formulario.password, hash_objetivo)
    if fila is None or not contrasena_valida:
        limitador.registrar_fallo(usuario_entrada)
        raise ErrorAPI(
            "CREDENCIALES_INVALIDAS",
            "Usuario o contraseña incorrectos.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        )

    if not bool(fila["activo"]):
        raise ErrorAPI(
            "CUENTA_INACTIVA",
            "La cuenta de usuario está desactivada.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        )

    limitador.limpiar_usuario(usuario_entrada)
    config = request.app.state.config
    token = crear_token_acceso(
        usuario=str(fila["usuario"]),
        rol=str(fila["rol"]),
        clave_jwt=config.clave_jwt,
        minutos_expiracion=config.minutos_expiracion_jwt,
    )
    return RespuestaToken(
        access_token=token,
        token_type="bearer",
        expira_en_segundos=config.minutos_expiracion_jwt * 60,
        rol=str(fila["rol"]),
    )


@router.get(
    "/yo",
    response_model=UsuarioSalida,
    summary="Consultar perfil del usuario autenticado",
    description="Devuelve los datos del usuario asociado al token JWT actual.",
    responses={401: {"model": RespuestaError}},
)
def obtener_perfil_actual(
    request: Request,
    actual: UsuarioAutenticado = Depends(obtener_usuario_actual),
) -> UsuarioSalida:
    conexion = request.app.state.abrir_bd()
    try:
        fila = conexion.execute(
            "SELECT id, usuario, nombre, rol, activo, creado_en FROM usuarios WHERE id = ?",
            (actual.id,),
        ).fetchone()
    finally:
        conexion.close()

    if fila is None:
        raise ErrorAPI("NO_ENCONTRADO", "Usuario no encontrado.", estado_http=404)

    return UsuarioSalida(
        id=int(fila["id"]),
        usuario=str(fila["usuario"]),
        nombre=str(fila["nombre"]),
        rol=str(fila["rol"]),
        activo=bool(fila["activo"]),
        creado_en=str(fila["creado_en"]),
    )
