# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Pruebas de autenticación JWT, scrypt, límite de intentos y control de roles."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from inventario.rutas import auth as rutas_auth
from inventario.seguridad import (
    ALGORITMO_JWT,
    HASH_FICTICIO,
    LimitadorIntentos,
    crear_token_acceso,
    hashear_contrasena,
    verificar_contrasena,
)
from tests.conftest import CLAVE_PRUEBA, verificar_formato_error


def test_hash_scrypt_usa_sal_aleatoria_y_verifica() -> None:
    hash_a = hashear_contrasena("ClavePrueba123!")
    hash_b = hashear_contrasena("ClavePrueba123!")
    assert hash_a.startswith("scrypt$")
    assert hash_a != hash_b
    assert verificar_contrasena("ClavePrueba123!", hash_a)
    assert verificar_contrasena("ClavePrueba123!", hash_b)
    assert not verificar_contrasena("OtraClave123!", hash_a)
    assert not verificar_contrasena("ClavePrueba123!", "formato-corrupto")


def test_login_correcto_devuelve_jwt_valido_30_min(cliente: TestClient) -> None:
    resp = cliente.post(
        "/auth/token",
        data={"username": "encargado", "password": "EncargadoClave2026!"},
    )
    assert resp.status_code == 200
    cuerpo = resp.json()
    assert cuerpo["token_type"] == "bearer"
    assert cuerpo["expira_en_segundos"] == 1800
    assert cuerpo["rol"] == "encargado"

    carga = jwt.decode(cuerpo["access_token"], CLAVE_PRUEBA, algorithms=[ALGORITMO_JWT])
    assert carga["sub"] == "encargado"
    assert carga["rol"] == "encargado"
    assert carga["exp"] - carga["iat"] == 1800


def test_login_incorrecto_devuelve_401_uniforme(cliente: TestClient) -> None:
    r1 = cliente.post("/auth/token", data={"username": "admin", "password": "incorrecta"})
    err1 = verificar_formato_error(r1, 401)
    assert err1["codigo"] == "CREDENCIALES_INVALIDAS"

    r2 = cliente.post("/auth/token", data={"username": "no_existe", "password": "x"})
    err2 = verificar_formato_error(r2, 401)
    assert err2["codigo"] == "CREDENCIALES_INVALIDAS"


def test_sin_token_caducado_y_manipulado_devuelven_401(cliente: TestClient) -> None:
    # Sin token
    r_sin = cliente.get("/productos")
    verificar_formato_error(r_sin, 401)

    # Token caducado
    hace_una_hora = datetime.now(UTC) - timedelta(hours=1)
    token_caducado = crear_token_acceso(
        usuario="admin",
        rol="admin",
        clave_jwt=CLAVE_PRUEBA,
        minutos_expiracion=30,
        ahora=hace_una_hora,
    )
    r_cad = cliente.get("/productos", headers={"Authorization": f"Bearer {token_caducado}"})
    err_cad = verificar_formato_error(r_cad, 401)
    assert err_cad["codigo"] == "TOKEN_CADUCADO"

    # Token firmado con otra clave (manipulado)
    token_falso = crear_token_acceso(
        usuario="admin",
        rol="admin",
        clave_jwt="otra-clave-completamente-distinta-123",
    )
    r_man = cliente.get("/productos", headers={"Authorization": f"Bearer {token_falso}"})
    err_man = verificar_formato_error(r_man, 401)
    assert err_man["codigo"] == "TOKEN_INVALIDO"

    # Token con payload alterado manteniendo firma original
    token_bueno = crear_token_acceso(usuario="lectura", rol="lectura", clave_jwt=CLAVE_PRUEBA)
    partes = token_bueno.split(".")
    token_alterado = f"{partes[0]}.{partes[1][:-2]}AA.{partes[2]}"
    r_alt = cliente.get("/productos", headers={"Authorization": f"Bearer {token_alterado}"})
    verificar_formato_error(r_alt, 401)


def test_limite_intentos_login_bloquea_con_429_y_expira(app_prueba, cliente: TestClient) -> None:
    reloj_actual = [1000.0]
    app_prueba.state.limitador_login = LimitadorIntentos(
        max_intentos=5,
        ventana_segundos=900,
        reloj=lambda: reloj_actual[0],
    )

    for _ in range(5):
        r = cliente.post("/auth/token", data={"username": "admin", "password": "mal"})
        verificar_formato_error(r, 401)

    # El sexto intento debe devolver 429 incluso si la contraseña ahora es correcta
    r_bloq = cliente.post(
        "/auth/token",
        data={"username": "admin", "password": "AdminClave2026!"},
    )
    err = verificar_formato_error(r_bloq, 429)
    assert err["codigo"] == "DEMASIADOS_INTENTOS"

    # Tras pasar los 15 minutos (901 s), el usuario puede autenticarse de nuevo
    reloj_actual[0] += 901.0
    r_ok = cliente.post(
        "/auth/token",
        data={"username": "admin", "password": "AdminClave2026!"},
    )
    assert r_ok.status_code == 200


def test_matriz_permisos_por_rol(
    cliente: TestClient,
    auth_admin: dict[str, str],
    auth_encargado: dict[str, str],
    auth_lectura: dict[str, str],
    datos_base: dict,
) -> None:
    prod_id = datos_base["producto"]["id"]
    cat_id = datos_base["categoria"]["id"]
    prov_id = datos_base["proveedor"]["id"]

    # Rol lectura: solo GET permitido (salvo /usuarios que es exclusivo de admin)
    for ruta in (
        "/auth/yo",
        "/productos",
        f"/productos/{prod_id}",
        "/categorias",
        "/proveedores",
        "/movimientos",
        "/reportes/valor-inventario",
        "/reportes/bajo-minimo",
    ):
        assert cliente.get(ruta, headers=auth_lectura).status_code == 200, ruta

    verificar_formato_error(cliente.get("/usuarios", headers=auth_lectura), 403)
    verificar_formato_error(
        cliente.post("/categorias", json={"nombre": "Nueva"}, headers=auth_lectura), 403
    )
    verificar_formato_error(
        cliente.post("/proveedores", json={"nombre": "Otro"}, headers=auth_lectura), 403
    )
    verificar_formato_error(
        cliente.post(
            "/productos",
            json={
                "sku": "PROH-1",
                "nombre": "No permitido",
                "categoria_id": cat_id,
                "precio_centavos": 1000,
            },
            headers=auth_lectura,
        ),
        403,
    )
    verificar_formato_error(
        cliente.post(
            "/movimientos",
            json={
                "producto_id": prod_id,
                "tipo": "entrada",
                "cantidad": 5,
                "motivo": "Intento no autorizado",
            },
            headers=auth_lectura,
        ),
        403,
    )
    verificar_formato_error(cliente.delete(f"/productos/{prod_id}", headers=auth_lectura), 403)

    # Rol encargado: productos, proveedores y movimientos; NO usuarios ni escritura en categorías
    verificar_formato_error(cliente.get("/usuarios", headers=auth_encargado), 403)
    verificar_formato_error(
        cliente.post(
            "/usuarios",
            json={
                "usuario": "nuevo1",
                "nombre": "Nuevo Usuario",
                "rol": "lectura",
                "contrasena": "ClaveValida2026!",
            },
            headers=auth_encargado,
        ),
        403,
    )
    verificar_formato_error(
        cliente.post(
            "/categorias",
            json={"nombre": "Plomería", "descripcion": "Tubería"},
            headers=auth_encargado,
        ),
        403,
    )
    verificar_formato_error(
        cliente.put(
            f"/categorias/{cat_id}",
            json={"nombre": "Herramientas Editadas"},
            headers=auth_encargado,
        ),
        403,
    )
    verificar_formato_error(
        cliente.delete(f"/categorias/{cat_id}", headers=auth_encargado),
        403,
    )

    assert (
        cliente.put(
            f"/proveedores/{prov_id}",
            json={"nombre": "Proveedor Central", "contacto": "Actualizado"},
            headers=auth_encargado,
        ).status_code
        == 200
    )
    nuevo_prod = cliente.post(
        "/productos",
        json={
            "sku": "ENC-001",
            "nombre": "Desarmador plano",
            "categoria_id": cat_id,
            "precio_centavos": 5500,
        },
        headers=auth_encargado,
    )
    assert nuevo_prod.status_code == 201
    nuevo_prod_id = nuevo_prod.json()["id"]
    assert (
        cliente.patch(
            f"/productos/{nuevo_prod_id}",
            json={"precio_centavos": 6200},
            headers=auth_encargado,
        ).status_code
        == 200
    )
    assert cliente.delete(f"/productos/{nuevo_prod_id}", headers=auth_encargado).status_code == 204

    assert (
        cliente.post(
            "/movimientos",
            json={
                "producto_id": prod_id,
                "tipo": "entrada",
                "cantidad": 10,
                "motivo": "Surtido inicial",
            },
            headers=auth_encargado,
        ).status_code
        == 201
    )

    # Rol admin: puede gestionar usuarios y categorías
    assert cliente.get("/usuarios", headers=auth_admin).status_code == 200
    assert (
        cliente.post(
            "/categorias",
            json={"nombre": "Plomería", "descripcion": "Tubería"},
            headers=auth_admin,
        ).status_code
        == 201
    )


def test_crud_usuarios_y_contrasena_nunca_expuesta(
    cliente: TestClient, auth_admin: dict[str, str]
) -> None:
    creado = cliente.post(
        "/usuarios",
        json={
            "usuario": "operador.bodega",
            "nombre": "Operador Bodega",
            "rol": "encargado",
            "contrasena": "SuperSecreta2026!",
        },
        headers=auth_admin,
    )
    assert creado.status_code == 201
    datos = creado.json()
    for campo_secreto in ("contrasena", "hash_contrasena", "password"):
        assert campo_secreto not in datos
    assert "SuperSecreta2026!" not in creado.text

    # Duplicado -> 409
    dup = cliente.post(
        "/usuarios",
        json={
            "usuario": "OPERADOR.BODEGA",
            "nombre": "Otro",
            "rol": "lectura",
            "contrasena": "OtraClave2026!",
        },
        headers=auth_admin,
    )
    verificar_formato_error(dup, 409)

    # Listado, detalle, perfil y actualización nunca exponen contraseñas
    uid = datos["id"]
    for resp in (
        cliente.get("/usuarios", headers=auth_admin),
        cliente.get(f"/usuarios/{uid}", headers=auth_admin),
        cliente.get("/auth/yo", headers=auth_admin),
        cliente.patch(
            f"/usuarios/{uid}",
            json={"nombre": "Operador Actualizado", "contrasena": "NuevaSecreta2026!"},
            headers=auth_admin,
        ),
    ):
        assert resp.status_code == 200
        assert "hash_contrasena" not in resp.text
        assert "contrasena" not in resp.text
        assert "NuevaSecreta2026!" not in resp.text

    # El usuario puede entrar con la nueva contraseña
    login_ok = cliente.post(
        "/auth/token",
        data={"username": "operador.bodega", "password": "NuevaSecreta2026!"},
    )
    assert login_ok.status_code == 200
    token_operador = login_ok.json()["access_token"]

    # Al desactivarlo, su token deja de funcionar y tampoco puede iniciar sesión
    assert (
        cliente.patch(f"/usuarios/{uid}", json={"activo": False}, headers=auth_admin).status_code
        == 200
    )
    verificar_formato_error(
        cliente.get("/productos", headers={"Authorization": f"Bearer {token_operador}"}),
        401,
    )
    verificar_formato_error(
        cliente.post(
            "/auth/token",
            data={"username": "operador.bodega", "password": "NuevaSecreta2026!"},
        ),
        401,
    )

    # El admin no puede eliminarse ni desactivarse a sí mismo
    yo_id = cliente.get("/auth/yo", headers=auth_admin).json()["id"]
    verificar_formato_error(
        cliente.patch(f"/usuarios/{yo_id}", json={"activo": False}, headers=auth_admin), 409
    )
    verificar_formato_error(cliente.delete(f"/usuarios/{yo_id}", headers=auth_admin), 409)

    # Eliminar usuario sin movimientos -> 204
    assert cliente.delete(f"/usuarios/{uid}", headers=auth_admin).status_code == 204
    verificar_formato_error(cliente.get(f"/usuarios/{uid}", headers=auth_admin), 404)


def test_limitador_no_crea_entradas_al_consultar_y_acota_memoria() -> None:
    reloj = [100.0]
    limitador = LimitadorIntentos(
        max_intentos=3,
        ventana_segundos=60,
        max_entradas=3,
        reloj=lambda: reloj[0],
    )

    # Consultar usuarios inexistentes no debe crear entradas en memoria
    assert not limitador.esta_bloqueado("fantasma1")
    assert not limitador.esta_bloqueado("fantasma2")
    assert limitador._intentos == {}

    # Tras expirar la ventana, la cola vacía se elimina automáticamente
    limitador.registrar_fallo("alice")
    assert "alice" in limitador._intentos
    reloj[0] += 61.0
    assert not limitador.esta_bloqueado("alice")
    assert "alice" not in limitador._intentos

    # El número de claves almacenadas nunca supera max_entradas
    for i in range(6):
        limitador.registrar_fallo(f"usuario_{i}")
    assert len(limitador._intentos) <= 3


def test_login_usuario_inexistente_verifica_hash_ficticio(
    cliente: TestClient, monkeypatch
) -> None:
    llamadas: list[tuple[str, str]] = []
    original = rutas_auth.verificar_contrasena

    def espiar_verificacion(contrasena: str, hash_almacenado: str) -> bool:
        llamadas.append((contrasena, hash_almacenado))
        return original(contrasena, hash_almacenado)

    monkeypatch.setattr(rutas_auth, "verificar_contrasena", espiar_verificacion)

    resp = cliente.post(
        "/auth/token",
        data={"username": "usuario_que_no_existe", "password": "CualquierPassword2026!"},
    )
    verificar_formato_error(resp, 401)
    assert len(llamadas) == 1
    assert llamadas[0][1] == HASH_FICTICIO
