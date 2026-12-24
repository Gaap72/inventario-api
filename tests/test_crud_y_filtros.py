# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Pruebas de CRUD, validaciones, paginación, filtros, ordenación y borrado lógico."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import verificar_formato_error


def test_crud_categorias_y_proveedores_con_restriccion_fk(
    cliente: TestClient, auth_admin: dict[str, str]
) -> None:
    # Categorías CRUD
    cat = cliente.post(
        "/categorias",
        json={"nombre": "Electricidad", "descripcion": "Cables y contactos"},
        headers=auth_admin,
    )
    assert cat.status_code == 201
    cat_id = cat.json()["id"]

    verificar_formato_error(
        cliente.post("/categorias", json={"nombre": "electricidad"}, headers=auth_admin), 409
    )
    assert (
        cliente.put(
            f"/categorias/{cat_id}",
            json={"nombre": "Electricidad Industrial", "descripcion": "Media y baja tensión"},
            headers=auth_admin,
        ).json()["nombre"]
        == "Electricidad Industrial"
    )

    # Proveedores CRUD
    prov = cliente.post(
        "/proveedores",
        json={"nombre": "Suministros Norte", "telefono": "800-555-0111"},
        headers=auth_admin,
    )
    assert prov.status_code == 201
    prov_id = prov.json()["id"]
    verificar_formato_error(
        cliente.post("/proveedores", json={"nombre": "SUMINISTROS NORTE"}, headers=auth_admin),
        409,
    )

    # Asociamos un producto: no debe permitir borrar categoría ni proveedor en uso
    prod = cliente.post(
        "/productos",
        json={
            "sku": "ELE-100",
            "nombre": "Contacto sencillo",
            "categoria_id": cat_id,
            "proveedor_id": prov_id,
            "precio_centavos": 4500,
        },
        headers=auth_admin,
    )
    assert prod.status_code == 201
    verificar_formato_error(cliente.delete(f"/categorias/{cat_id}", headers=auth_admin), 409)
    verificar_formato_error(cliente.delete(f"/proveedores/{prov_id}", headers=auth_admin), 409)

    # Al borrar el producto (sin movimientos -> físico 204), ya se pueden borrar categoría y proveedor
    assert cliente.delete(f"/productos/{prod.json()['id']}", headers=auth_admin).status_code == 204
    assert cliente.delete(f"/categorias/{cat_id}", headers=auth_admin).status_code == 204
    assert cliente.delete(f"/proveedores/{prov_id}", headers=auth_admin).status_code == 204


def test_validaciones_producto_y_stock_solo_por_movimientos(
    cliente: TestClient, auth_encargado: dict[str, str], datos_base: dict
) -> None:
    cat_id = datos_base["categoria"]["id"]
    prod_id = datos_base["producto"]["id"]

    # Stock inicial siempre es 0
    assert datos_base["producto"]["stock"] == 0

    # Precio negativo -> 422
    r_neg = cliente.post(
        "/productos",
        json={
            "sku": "NEG-001",
            "nombre": "Precio negativo",
            "categoria_id": cat_id,
            "precio_centavos": -100,
        },
        headers=auth_encargado,
    )
    verificar_formato_error(r_neg, 422)

    # SKU duplicado -> 409
    r_dup = cliente.post(
        "/productos",
        json={
            "sku": "her-001",
            "nombre": "Duplicado",
            "categoria_id": cat_id,
            "precio_centavos": 1000,
        },
        headers=auth_encargado,
    )
    verificar_formato_error(r_dup, 409)

    # Categoría inexistente -> 404
    r_cat = cliente.post(
        "/productos",
        json={
            "sku": "SIN-CAT",
            "nombre": "Sin categoría",
            "categoria_id": 9999,
            "precio_centavos": 1000,
        },
        headers=auth_encargado,
    )
    verificar_formato_error(r_cat, 404)

    # Intentar modificar stock directamente vía PATCH -> 422 (campo no permitido)
    r_stock = cliente.patch(
        f"/productos/{prod_id}",
        json={"stock": 50},
        headers=auth_encargado,
    )
    verificar_formato_error(r_stock, 422)
    assert cliente.get(f"/productos/{prod_id}", headers=auth_encargado).json()["stock"] == 0

    # Actualizar metadatos válidos funciona sin tocar el stock
    r_upd = cliente.patch(
        f"/productos/{prod_id}",
        json={"precio_centavos": 19900, "proveedor_id": None},
        headers=auth_encargado,
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["precio_centavos"] == 19900
    assert r_upd.json()["proveedor_id"] is None
    assert r_upd.json()["stock"] == 0

    # PATCH con SKU duplicado de otro producto -> 409
    otro = cliente.post(
        "/productos",
        json={
            "sku": "HER-002",
            "nombre": "Pinza de presión",
            "categoria_id": cat_id,
            "precio_centavos": 14500,
        },
        headers=auth_encargado,
    )
    assert otro.status_code == 201
    r_patch_dup = cliente.patch(
        f"/productos/{otro.json()['id']}",
        json={"sku": "her-001"},
        headers=auth_encargado,
    )
    err_dup = verificar_formato_error(r_patch_dup, 409)
    assert err_dup["codigo"] == "SKU_DUPLICADO"


def test_borrado_logico_conserva_historial_de_movimientos(
    cliente: TestClient, auth_encargado: dict[str, str], datos_base: dict
) -> None:
    prod_id = datos_base["producto"]["id"]

    # Registramos una entrada para generar historial
    mov = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "entrada",
            "cantidad": 8,
            "motivo": "Compra inicial",
        },
        headers=auth_encargado,
    )
    assert mov.status_code == 201

    # DELETE sobre producto con movimientos -> 200 y desactivado (no borra historial)
    r_del = cliente.delete(f"/productos/{prod_id}", headers=auth_encargado)
    assert r_del.status_code == 200
    cuerpo = r_del.json()
    assert cuerpo["desactivado"] is True
    assert cuerpo["producto"]["activo"] is False

    # El historial sigue intacto
    hist = cliente.get(f"/movimientos?producto_id={prod_id}", headers=auth_encargado)
    assert hist.status_code == 200
    assert hist.json()["total"] == 1

    # No aparece en listado activo por defecto, sí al filtrar inactivos
    assert cliente.get("/productos", headers=auth_encargado).json()["total"] == 0
    assert cliente.get("/productos?activo=false", headers=auth_encargado).json()["total"] == 1
    assert (
        cliente.get("/productos?incluir_inactivos=true", headers=auth_encargado).json()["total"]
        == 1
    )

    # No se permiten movimientos sobre productos inactivos (409)
    r_mov_inactivo = cliente.post(
        "/movimientos",
        json={
            "producto_id": prod_id,
            "tipo": "salida",
            "cantidad": 1,
            "motivo": "Venta no permitida",
        },
        headers=auth_encargado,
    )
    verificar_formato_error(r_mov_inactivo, 409)


def test_paginacion_busqueda_filtros_y_orden_productos(
    cliente: TestClient,
    auth_admin: dict[str, str],
    auth_encargado: dict[str, str],
    auth_lectura: dict[str, str],
) -> None:
    cat_a = cliente.post("/categorias", json={"nombre": "Plomería"}, headers=auth_admin).json()
    cat_b = cliente.post("/categorias", json={"nombre": "Pintura"}, headers=auth_admin).json()

    articulos = [
        ("PLO-01", "Codo PVC 1/2", cat_a["id"], 950, 10, 4),   # bajo mínimo
        ("PLO-02", "Llave de paso", cat_a["id"], 14800, 5, 12),
        ("PIN-01", "Brocha 3 pulgadas", cat_b["id"], 6400, 10, 10),  # igual al mínimo (NO bajo)
        ("PIN-02", "Pintura vinílica", cat_b["id"], 41500, 8, 2),    # bajo mínimo
        ("PIN-03", "Rodillo felpa", cat_b["id"], 11800, 6, 9),
    ]
    for sku, nombre, cat_id, precio, minimo, entrada in articulos:
        p = cliente.post(
            "/productos",
            json={
                "sku": sku,
                "nombre": nombre,
                "categoria_id": cat_id,
                "precio_centavos": precio,
                "stock_minimo": minimo,
            },
            headers=auth_encargado,
        ).json()
        cliente.post(
            "/movimientos",
            json={
                "producto_id": p["id"],
                "tipo": "entrada",
                "cantidad": entrada,
                "motivo": "Carga inicial",
            },
            headers=auth_encargado,
        )

    # Paginación y orden por precio descendente
    pag1 = cliente.get("/productos?limite=2&desplazamiento=0&orden=-precio", headers=auth_lectura)
    assert pag1.status_code == 200
    d1 = pag1.json()
    assert d1["total"] == 5
    assert [e["sku"] for e in d1["elementos"]] == ["PIN-02", "PLO-02"]

    pag2 = cliente.get("/productos?limite=2&desplazamiento=2&orden=-precio", headers=auth_lectura)
    assert [e["sku"] for e in pag2.json()["elementos"]] == ["PIN-03", "PIN-01"]

    # Límite por encima del máximo permitido (100) -> 422
    verificar_formato_error(cliente.get("/productos?limite=101", headers=auth_lectura), 422)

    # Búsqueda por texto (SKU y nombre)
    b_sku = cliente.get("/productos?buscar=PLO-02", headers=auth_lectura).json()
    assert [e["sku"] for e in b_sku["elementos"]] == ["PLO-02"]
    b_nom = cliente.get("/productos?buscar=vinílica", headers=auth_lectura).json()
    assert [e["sku"] for e in b_nom["elementos"]] == ["PIN-02"]

    # Filtro por categoría
    f_cat = cliente.get(f"/productos?categoria_id={cat_b['id']}&orden=sku", headers=auth_lectura)
    assert [e["sku"] for e in f_cat.json()["elementos"]] == ["PIN-01", "PIN-02", "PIN-03"]

    # Filtro por bajo_minimo=true
    f_bajo = cliente.get("/productos?bajo_minimo=true&orden=sku", headers=auth_lectura).json()
    assert f_bajo["total"] == 2
    assert [e["sku"] for e in f_bajo["elementos"]] == ["PIN-02", "PLO-01"]


def test_busqueda_escapa_comodines_like(
    cliente: TestClient,
    auth_encargado: dict[str, str],
    auth_lectura: dict[str, str],
    datos_base: dict,
) -> None:
    cat_id = datos_base["categoria"]["id"]
    p_esp = cliente.post(
        "/productos",
        json={
            "sku": "ESP_100",
            "nombre": "Lija grano 100% carburo",
            "descripcion": "Hoja impermeable",
            "categoria_id": cat_id,
            "precio_centavos": 2500,
        },
        headers=auth_encargado,
    )
    assert p_esp.status_code == 201

    # Buscar '%' o '_' no debe actuar como comodín que devuelva todos los productos
    r_pct = cliente.get("/productos?buscar=%25", headers=auth_lectura)
    assert r_pct.status_code == 200
    assert [e["sku"] for e in r_pct.json()["elementos"]] == ["ESP_100"]

    r_guion = cliente.get("/productos?buscar=_", headers=auth_lectura)
    assert r_guion.status_code == 200
    assert [e["sku"] for e in r_guion.json()["elementos"]] == ["ESP_100"]


def test_nombres_solo_con_espacios_devuelven_422(
    cliente: TestClient, auth_admin: dict[str, str], datos_base: dict
) -> None:
    cat_id = datos_base["categoria"]["id"]
    prov_id = datos_base["proveedor"]["id"]
    prod_id = datos_base["producto"]["id"]
    usuario_id = cliente.get("/auth/yo", headers=auth_admin).json()["id"]
    producto = {"sku": "ESP-001", "categoria_id": cat_id, "precio_centavos": 1000}
    usuario = {"usuario": "nuevo", "rol": "lectura", "contrasena": "ClaveNueva2026!"}

    for metodo, ruta, datos in (
        ("POST", "/categorias", {}),
        ("PUT", f"/categorias/{cat_id}", {}),
        ("POST", "/proveedores", {}),
        ("PUT", f"/proveedores/{prov_id}", {}),
        ("POST", "/productos", producto),
        ("PATCH", f"/productos/{prod_id}", {}),
        ("POST", "/usuarios", usuario),
        ("PATCH", f"/usuarios/{usuario_id}", {}),
    ):
        # "  a  " cumple la longitud mínima solo si se cuentan los espacios; 5 no es texto
        for nombre in ("    ", "  a  ", 5):
            respuesta = cliente.request(
                metodo, ruta, json={**datos, "nombre": nombre}, headers=auth_admin
            )
            verificar_formato_error(respuesta, 422)

    # Un nombre válido rodeado de espacios se guarda recortado
    creada = cliente.post("/categorias", json={"nombre": "  Jardín  "}, headers=auth_admin)
    assert creada.status_code == 201
    assert creada.json()["nombre"] == "Jardín"


def test_numeros_fuera_de_limite_devuelven_422(
    cliente: TestClient,
    auth_admin: dict[str, str],
    auth_encargado: dict[str, str],
    datos_base: dict,
) -> None:
    enorme = 10**20
    cat_id = datos_base["categoria"]["id"]
    prod_id = datos_base["producto"]["id"]

    # Parámetros de ruta y consulta desbordados o <= 0 -> 422 (nunca 500)
    for ruta in (
        f"/productos/{enorme}",
        "/productos/0",
        f"/categorias/{enorme}",
        f"/proveedores/{enorme}",
        f"/usuarios/{enorme}",
        f"/productos?desplazamiento={enorme}",
        f"/productos?categoria_id={enorme}",
        f"/movimientos?producto_id={enorme}",
        f"/movimientos?desplazamiento={enorme}",
    ):
        verificar_formato_error(cliente.get(ruta, headers=auth_admin), 422)

    # Campos numéricos fuera de rango en alta y edición de producto -> 422
    verificar_formato_error(
        cliente.post(
            "/productos",
            json={
                "sku": "BIG-001",
                "nombre": "Precio desbordado",
                "categoria_id": cat_id,
                "precio_centavos": enorme,
            },
            headers=auth_encargado,
        ),
        422,
    )
    verificar_formato_error(
        cliente.post(
            "/productos",
            json={
                "sku": "BIG-002",
                "nombre": "Mínimo desbordado",
                "categoria_id": cat_id,
                "precio_centavos": 1000,
                "stock_minimo": enorme,
            },
            headers=auth_encargado,
        ),
        422,
    )
    verificar_formato_error(
        cliente.patch(
            f"/productos/{prod_id}",
            json={"precio_centavos": enorme},
            headers=auth_encargado,
        ),
        422,
    )
