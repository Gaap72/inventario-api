# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Fixtures compartidas con base de datos temporal aislada por prueba."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from inventario.app import crear_app
from inventario.bd import abrir_conexion, transaccion
from inventario.seguridad import ahora_utc_iso, hashear_contrasena

CLAVE_PRUEBA = "clave-secreta-de-pruebas-inventario-2026"

USUARIOS_PRUEBA = (
    ("admin", "AdminClave2026!", "Admin Pruebas", "admin"),
    ("encargado", "EncargadoClave2026!", "Encargado Pruebas", "encargado"),
    ("lectura", "LecturaClave2026!", "Lectura Pruebas", "lectura"),
)


def verificar_formato_error(respuesta: Any, estado_esperado: int) -> dict[str, str]:
    """Comprueba que la respuesta tenga el código HTTP y el JSON uniforme de error."""
    assert respuesta.status_code == estado_esperado
    cuerpo = respuesta.json()
    assert set(cuerpo.keys()) == {"error"}
    assert set(cuerpo["error"].keys()) == {"codigo", "mensaje"}
    assert isinstance(cuerpo["error"]["codigo"], str) and cuerpo["error"]["codigo"]
    assert isinstance(cuerpo["error"]["mensaje"], str) and cuerpo["error"]["mensaje"]
    return cuerpo["error"]


@pytest.fixture()
def bd_temporal(tmp_path: Path) -> Path:
    return tmp_path / "inventario_test.db"


@pytest.fixture()
def app_prueba(bd_temporal: Path):
    app = crear_app(ruta_bd=bd_temporal, clave_jwt=CLAVE_PRUEBA)
    ahora = ahora_utc_iso()
    conexion = abrir_conexion(bd_temporal)
    try:
        with transaccion(conexion, inmediata=True):
            for usuario, contrasena, nombre, rol in USUARIOS_PRUEBA:
                conexion.execute(
                    """
                    INSERT INTO usuarios (usuario, nombre, rol, hash_contrasena, activo, creado_en)
                    VALUES (?, ?, ?, ?, 1, ?)
                    """,
                    (usuario, nombre, rol, hashear_contrasena(contrasena), ahora),
                )
    finally:
        conexion.close()
    return app


@pytest.fixture()
def cliente(app_prueba) -> TestClient:
    with TestClient(app_prueba) as c:
        yield c


def obtener_cabeceras(cliente: TestClient, usuario: str, contrasena: str) -> dict[str, str]:
    resp = cliente.post(
        "/auth/token",
        data={"username": usuario, "password": contrasena},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def auth_admin(cliente: TestClient) -> dict[str, str]:
    return obtener_cabeceras(cliente, "admin", "AdminClave2026!")


@pytest.fixture()
def auth_encargado(cliente: TestClient) -> dict[str, str]:
    return obtener_cabeceras(cliente, "encargado", "EncargadoClave2026!")


@pytest.fixture()
def auth_lectura(cliente: TestClient) -> dict[str, str]:
    return obtener_cabeceras(cliente, "lectura", "LecturaClave2026!")


@pytest.fixture()
def datos_base(cliente: TestClient, auth_admin: dict[str, str]) -> dict[str, Any]:
    """Crea una categoría, un proveedor y un producto base para pruebas."""
    cat = cliente.post(
        "/categorias",
        json={"nombre": "Herramientas", "descripcion": "Uso general"},
        headers=auth_admin,
    )
    assert cat.status_code == 201
    prov = cliente.post(
        "/proveedores",
        json={"nombre": "Proveedor Central", "contacto": "Mostrador", "telefono": "800-555-0100"},
        headers=auth_admin,
    )
    assert prov.status_code == 201
    prod = cliente.post(
        "/productos",
        json={
            "sku": "HER-001",
            "nombre": "Martillo 16 oz",
            "descripcion": "Acero forjado",
            "categoria_id": cat.json()["id"],
            "proveedor_id": prov.json()["id"],
            "precio_centavos": 18500,
            "stock_minimo": 5,
        },
        headers=auth_admin,
    )
    assert prod.status_code == 201
    return {
        "categoria": cat.json(),
        "proveedor": prov.json(),
        "producto": prod.json(),
    }
