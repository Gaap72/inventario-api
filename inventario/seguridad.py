# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Seguridad: hash scrypt, tokens JWT HS256, control de roles y límite de intentos."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from inventario.errores import ErrorAPI

ALGORITMO_JWT = "HS256"
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32

# Hash ficticio con los mismos parámetros scrypt para igualar tiempos cuando el usuario no existe
HASH_FICTICIO = (
    f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${'00' * 16}${'00' * SCRYPT_DKLEN}"
)

esquema_oauth2 = OAuth2PasswordBearer(
    tokenUrl="/auth/token",
    auto_error=False,
    description="Token JWT Bearer obtenido en POST /auth/token.",
)


def ahora_utc_iso() -> str:
    """Devuelve la marca de tiempo UTC actual en formato ISO-8601 con sufijo Z."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def hashear_contrasena(contrasena: str) -> str:
    """Genera un hash scrypt con sal aleatoria de 16 bytes."""
    sal = secrets.token_bytes(16)
    derivado = hashlib.scrypt(
        contrasena.encode("utf-8"),
        salt=sal,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${sal.hex()}${derivado.hex()}"


def verificar_contrasena(contrasena: str, hash_almacenado: str) -> bool:
    """Verifica una contraseña contra su hash scrypt en tiempo constante."""
    try:
        algoritmo, n_str, r_str, p_str, sal_hex, hash_hex = hash_almacenado.split("$")
        if algoritmo != "scrypt":
            return False
        sal = bytes.fromhex(sal_hex)
        esperado = bytes.fromhex(hash_hex)
        calculado = hashlib.scrypt(
            contrasena.encode("utf-8"),
            salt=sal,
            n=int(n_str),
            r=int(r_str),
            p=int(p_str),
            dklen=len(esperado),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculado, esperado)


def crear_token_acceso(
    *,
    usuario: str,
    rol: str,
    clave_jwt: str,
    minutos_expiracion: int = 30,
    ahora: datetime | None = None,
) -> str:
    """Firma un token JWT HS256 con sub, rol, iat y exp."""
    instante = ahora if ahora is not None else datetime.now(UTC)
    carga: dict[str, Any] = {
        "sub": usuario,
        "rol": rol,
        "iat": int(instante.timestamp()),
        "exp": int((instante + timedelta(minutes=minutos_expiracion)).timestamp()),
    }
    return jwt.encode(carga, clave_jwt, algorithm=ALGORITMO_JWT)


def decodificar_token(token: str, clave_jwt: str) -> dict[str, Any]:
    """Valida firma y caducidad del token JWT; lanza ErrorAPI 401 si falla."""
    try:
        datos = jwt.decode(
            token,
            clave_jwt,
            algorithms=[ALGORITMO_JWT],
            options={"require": ["sub", "rol", "iat", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ErrorAPI(
            "TOKEN_CADUCADO",
            "El token de acceso ha caducado. Inicia sesión nuevamente.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        raise ErrorAPI(
            "TOKEN_INVALIDO",
            "El token de acceso no es válido.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        ) from exc

    if not isinstance(datos, dict) or not datos.get("sub") or not datos.get("rol"):
        raise ErrorAPI(
            "TOKEN_INVALIDO",
            "El token de acceso no contiene los campos requeridos.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        )
    return datos


class LimitadorIntentos:
    """Limitador en memoria de intentos fallidos por usuario con ventana deslizante."""

    def __init__(
        self,
        *,
        max_intentos: int = 5,
        ventana_segundos: int = 900,
        max_entradas: int = 10_000,
        reloj: Callable[[], float] | None = None,
    ) -> None:
        self._max_intentos = max_intentos
        self._ventana_segundos = ventana_segundos
        self._max_entradas = max_entradas
        self._reloj = reloj or time.monotonic
        self._bloqueo = threading.Lock()
        self._intentos: dict[str, deque[float]] = {}

    def _limpiar(self, clave: str, ahora: float) -> deque[float] | None:
        cola = self._intentos.get(clave)
        if cola is None:
            return None
        limite = ahora - self._ventana_segundos
        while cola and cola[0] <= limite:
            cola.popleft()
        if not cola:
            del self._intentos[clave]
            return None
        return cola

    def _purgar_expirados(self, ahora: float) -> None:
        limite = ahora - self._ventana_segundos
        expiradas: list[str] = []
        for clave, cola in self._intentos.items():
            while cola and cola[0] <= limite:
                cola.popleft()
            if not cola:
                expiradas.append(clave)
        for clave in expiradas:
            del self._intentos[clave]

    def esta_bloqueado(self, usuario: str) -> bool:
        """Indica si el usuario alcanzó el máximo de intentos fallidos en la ventana."""
        clave = usuario.strip().lower()
        with self._bloqueo:
            cola = self._limpiar(clave, self._reloj())
            return cola is not None and len(cola) >= self._max_intentos

    def registrar_fallo(self, usuario: str) -> None:
        """Registra un intento fallido de inicio de sesión."""
        clave = usuario.strip().lower()
        with self._bloqueo:
            ahora = self._reloj()
            cola = self._limpiar(clave, ahora)
            if cola is None:
                if len(self._intentos) >= self._max_entradas:
                    self._purgar_expirados(ahora)
                if len(self._intentos) >= self._max_entradas:
                    mas_antigua = next(iter(self._intentos))
                    del self._intentos[mas_antigua]
                self._intentos[clave] = deque([ahora])
            else:
                cola.append(ahora)

    def limpiar_usuario(self, usuario: str) -> None:
        """Reinicia el contador tras un inicio de sesión exitoso."""
        clave = usuario.strip().lower()
        with self._bloqueo:
            self._intentos.pop(clave, None)


@dataclass(frozen=True)
class UsuarioAutenticado:
    """Representación del usuario autenticado inyectada en los endpoints."""

    id: int
    usuario: str
    nombre: str
    rol: str
    activo: bool


def obtener_usuario_actual(
    request: Request,
    token: str | None = Depends(esquema_oauth2),
) -> UsuarioAutenticado:
    """Dependencia FastAPI que valida el JWT y verifica que el usuario siga activo."""
    if not token:
        raise ErrorAPI(
            "NO_AUTORIZADO",
            "Se requiere un token de autenticación Bearer.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        )

    config = request.app.state.config
    datos = decodificar_token(token, config.clave_jwt)

    conexion = request.app.state.abrir_bd()
    try:
        fila = conexion.execute(
            "SELECT id, usuario, nombre, rol, activo FROM usuarios WHERE usuario = ?",
            (datos["sub"],),
        ).fetchone()
    finally:
        conexion.close()

    if fila is None or not bool(fila["activo"]):
        raise ErrorAPI(
            "NO_AUTORIZADO",
            "El usuario asociado al token no existe o está desactivado.",
            estado_http=401,
            cabeceras={"WWW-Authenticate": "Bearer"},
        )

    return UsuarioAutenticado(
        id=int(fila["id"]),
        usuario=str(fila["usuario"]),
        nombre=str(fila["nombre"]),
        rol=str(fila["rol"]),
        activo=bool(fila["activo"]),
    )


def requerir_roles(*roles_permitidos: str) -> Callable[..., UsuarioAutenticado]:
    """Genera una dependencia que exige uno de los roles indicados."""

    def verificar_rol(
        usuario: UsuarioAutenticado = Depends(obtener_usuario_actual),
    ) -> UsuarioAutenticado:
        if usuario.rol not in roles_permitidos:
            raise ErrorAPI(
                "PROHIBIDO",
                f"El rol '{usuario.rol}' no tiene permisos para realizar esta acción.",
                estado_http=403,
            )
        return usuario

    return verificar_rol
