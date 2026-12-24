# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Pruebas de movimientos, stock no negativo, concurrencia y exactitud de reportes."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from tests.conftest import verificar_formato_error


def test_movimientos_entrada_salida_ajuste_y_stock_no_negativo(
    cliente: TestClient, auth_encargado: dict[str, str], datos_base: dict
) -> None:
    prod_id = datos_base["producto"]["id"]

    # Entrada de 10
    r1 = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "entrada",
            "cantidad": 10,
            "motivo": "Recepción factura F-10",
        },
        headers=auth_encargado,
    )
    assert r1.status_code == 201
    assert r1.json()["stock_anterior"] == 0
    assert r1.json()["stock_posterior"] == 10
    assert r1.json()["usuario_nombre"] == "encargado"

    # Salida de 4 -> stock 6
    r2 = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "salida",
            "cantidad": 4,
            "motivo": "Venta mostrador #55",
        },
        headers=auth_encargado,
    )
    assert r2.status_code == 201
    assert r2.json()["stock_anterior"] == 10
    assert r2.json()["stock_posterior"] == 6

    # Ajuste negativo de -2 -> stock 4
    r3 = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "ajuste",
            "cantidad": -2,
            "motivo": "Merma detectada en conteo físico",
        },
        headers=auth_encargado,
    )
    assert r3.status_code == 201
    assert r3.json()["stock_posterior"] == 4

    # Salida mayor que el stock disponible -> 409 y el stock NO cambia
    r_insuf = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "salida",
            "cantidad": 5,
            "motivo": "Venta que excede stock",
        },
        headers=auth_encargado,
    )
    err = verificar_formato_error(r_insuf, 409)
    assert err["codigo"] == "STOCK_INSUFICIENTE"
    assert cliente.get(f"/productos/{prod_id}", headers=auth_encargado).json()["stock"] == 4

    # Ajuste negativo que dejaría stock < 0 -> 409
    r_aj_neg = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "ajuste",
            "cantidad": -5,
            "motivo": "Ajuste excesivo",
        },
        headers=auth_encargado,
    )
    verificar_formato_error(r_aj_neg, 409)

    # Validaciones de cantidad inválida -> 422
    verificar_formato_error(
        cliente.post(
            "/movimientos",
            json={"producto_id": prod_id, "tipo": "entrada", "cantidad": 0, "motivo": "Cero"},
            headers=auth_encargado,
        ),
        422,
    )
    verificar_formato_error(
        cliente.post(
            "/movimientos",
            json={"producto_id": prod_id, "tipo": "salida", "cantidad": -3, "motivo": "Negativa"},
            headers=auth_encargado,
        ),
        422,
    )
    verificar_formato_error(
        cliente.post(
            "/movimientos",
            json={"producto_id": prod_id, "tipo": "ajuste", "cantidad": 0, "motivo": "Cero"},
            headers=auth_encargado,
        ),
        422,
    )

    # Producto inexistente -> 404
    r_inex = cliente.post(
        "/movimientos",
        json={
            "producto_id": 999_999,
            "tipo": "entrada",
            "cantidad": 5,
            "motivo": "Producto que no existe",
        },
        headers=auth_encargado,
    )
    err_inex = verificar_formato_error(r_inex, 404)
    assert err_inex["codigo"] == "NO_ENCONTRADO"

    # Cantidades enormes que desbordarían SQLite o harían perder exactitud -> 422
    for cantidad_invalida in (10**20, -(10**20), 9 * 10**18):
        verificar_formato_error(
            cliente.post(
                "/movimientos",
                json={
                    "producto_id": prod_id,
                    "tipo": "entrada" if cantidad_invalida > 0 else "ajuste",
                    "cantidad": cantidad_invalida,
                    "motivo": "Cantidad fuera de límite",
                },
                headers=auth_encargado,
            ),
            422,
        )


def test_concurrencia_salidas_que_agotan_stock(
    app_prueba, cliente: TestClient, auth_encargado: dict[str, str], datos_base: dict
) -> None:
    prod_id = datos_base["producto"]["id"]

    # Cargamos exactamente 10 unidades
    assert (
        cliente.post(
            "/movimientos",
            json={
                "producto_id": prod_id,
                "tipo": "entrada",
                "cantidad": 10,
                "motivo": "Carga para prueba de concurrencia",
            },
            headers=auth_encargado,
        ).status_code
        == 201
    )

    # Disparamos dos salidas simultáneas de 7 unidades cada una: solo una puede ganar
    def intentar_salida(indice: int) -> int:
        with TestClient(app_prueba) as cliente_hilo:
            r = cliente_hilo.post(
                "/movimientos",
                json={
                    "producto_id": prod_id,
                    "tipo": "salida",
                    "cantidad": 7,
                    "motivo": f"Salida concurrente #{indice}",
                },
                headers=auth_encargado,
            )
            return r.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = sorted(pool.map(intentar_salida, [1, 2]))

    assert resultados == [201, 409]
    stock_final = cliente.get(f"/productos/{prod_id}", headers=auth_encargado).json()["stock"]
    assert stock_final == 3


def test_filtros_movimientos_por_producto_tipo_y_fechas(
    cliente: TestClient, auth_encargado: dict[str, str], datos_base: dict
) -> None:
    prod_id = datos_base["producto"]["id"]
    r1 = cliente.post(
        "/movimientos",
        json={"producto_id": prod_id, "tipo": "entrada", "cantidad": 12, "motivo": "Compra"},
        headers=auth_encargado,
    )
    r2 = cliente.post(
        "/movimientos",
        json={"producto_id": prod_id, "tipo": "salida", "cantidad": 3, "motivo": "Venta"},
        headers=auth_encargado,
    )
    assert r1.status_code == 201 and r2.status_code == 201

    hoy = r1.json()["fecha_utc"][:10]
    m_hoy = cliente.get(
        f"/movimientos?producto_id={prod_id}&desde={hoy}&hasta={hoy}",
        headers=auth_encargado,
    )
    assert m_hoy.status_code == 200
    assert m_hoy.json()["total"] == 2

    m_sal = cliente.get(
        f"/movimientos?producto_id={prod_id}&tipo=salida",
        headers=auth_encargado,
    )
    assert m_sal.json()["total"] == 1
    assert m_sal.json()["elementos"][0]["tipo"] == "salida"

    # Rango pasado sin resultados
    m_vacio = cliente.get(
        "/movimientos?desde=2020-01-01&hasta=2020-01-31",
        headers=auth_encargado,
    )
    assert m_vacio.json()["total"] == 0

    # Fecha mal formada o rango invertido -> 400 uniforme
    verificar_formato_error(
        cliente.get("/movimientos?desde=fecha-invalida", headers=auth_encargado), 400
    )
    verificar_formato_error(
        cliente.get("/movimientos?desde=2026-05-10&hasta=2026-05-01", headers=auth_encargado),
        400,
    )


def test_fechas_extremas_devuelven_400(
    cliente: TestClient, auth_lectura: dict[str, str]
) -> None:
    # Al convertirlas a UTC se salen del rango de años que admite datetime
    for filtro in (
        {"desde": "0001-01-01T00:00:00+05:00"},
        {"hasta": "9999-12-31T23:00:00-05:00"},
    ):
        error = verificar_formato_error(
            cliente.get("/movimientos", params=filtro, headers=auth_lectura), 400
        )
        assert error["codigo"] == "SOLICITUD_INVALIDA"


def test_reportes_cifras_exactas_y_exclusion_de_inactivos(
    cliente: TestClient,
    auth_admin: dict[str, str],
    auth_encargado: dict[str, str],
    auth_lectura: dict[str, str],
) -> None:
    cat1 = cliente.post("/categorias", json={"nombre": "Cat A"}, headers=auth_admin).json()
    cat2 = cliente.post("/categorias", json={"nombre": "Cat B"}, headers=auth_admin).json()

    # Producto 1 (Cat A): precio 12550 cts, stock 4, mínimo 6 -> valor 50200, faltante 2
    p1 = cliente.post(
        "/productos",
        json={
            "sku": "R-01",
            "nombre": "Artículo Uno",
            "categoria_id": cat1["id"],
            "precio_centavos": 12550,
            "stock_minimo": 6,
        },
        headers=auth_encargado,
    ).json()
    # Producto 2 (Cat A): precio 3000 cts, stock 10, mínimo 10 -> valor 30000, NO bajo mínimo
    p2 = cliente.post(
        "/productos",
        json={
            "sku": "R-02",
            "nombre": "Artículo Dos",
            "categoria_id": cat1["id"],
            "precio_centavos": 3000,
            "stock_minimo": 10,
        },
        headers=auth_encargado,
    ).json()
    # Producto 3 (Cat B): precio 9900 cts, stock 1, mínimo 5 -> valor 9900, faltante 4
    p3 = cliente.post(
        "/productos",
        json={
            "sku": "R-03",
            "nombre": "Artículo Tres",
            "categoria_id": cat2["id"],
            "precio_centavos": 9900,
            "stock_minimo": 5,
        },
        headers=auth_encargado,
    ).json()
    # Producto 4 (Cat B): se desactivará -> no debe sumar en reportes
    p4 = cliente.post(
        "/productos",
        json={
            "sku": "R-04",
            "nombre": "Artículo Desactivado",
            "categoria_id": cat2["id"],
            "precio_centavos": 50000,
            "stock_minimo": 10,
        },
        headers=auth_encargado,
    ).json()

    for pid, cant in ((p1["id"], 4), (p2["id"], 10), (p3["id"], 1), (p4["id"], 2)):
        cliente.post(
            "/movimientos",
            json={"producto_id": pid, "tipo": "entrada", "cantidad": cant, "motivo": "Carga"},
            headers=auth_encargado,
        )

    # Desactivamos p4 mediante DELETE (borrado lógico)
    assert cliente.delete(f"/productos/{p4['id']}", headers=auth_encargado).status_code == 200

    # Reporte valor-inventario
    rep_val = cliente.get("/reportes/valor-inventario", headers=auth_lectura)
    assert rep_val.status_code == 200
    datos_val = rep_val.json()
    assert datos_val["valor_total_centavos"] == (4 * 12550) + (10 * 3000) + (1 * 9900)
    assert datos_val["valor_total_centavos"] == 90100
    assert datos_val["total_productos_activos"] == 3
    assert datos_val["total_unidades"] == 15
    por_cat = {c["categoria_nombre"]: c for c in datos_val["por_categoria"]}
    assert por_cat["Cat A"]["valor_centavos"] == 80200
    assert por_cat["Cat A"]["total_unidades"] == 14
    assert por_cat["Cat B"]["valor_centavos"] == 9900
    assert por_cat["Cat B"]["total_unidades"] == 1

    # Reporte bajo-minimo (ordenado por mayor faltante: R-03 faltante 4, R-01 faltante 2)
    rep_bajo = cliente.get("/reportes/bajo-minimo", headers=auth_lectura)
    assert rep_bajo.status_code == 200
    datos_bajo = rep_bajo.json()
    assert datos_bajo["total"] == 2
    assert [(p["sku"], p["faltante"]) for p in datos_bajo["productos"]] == [
        ("R-03", 4),
        ("R-01", 2),
    ]
