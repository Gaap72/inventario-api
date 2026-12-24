# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Pruebas de configuración, salud, datos de demostración y esquema OpenAPI."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from inventario import __main__ as modulo_cli
from inventario.__main__ import main as cli_main
from inventario.app import crear_admin_inicial, crear_app
from inventario.bd import abrir_conexion, inicializar_bd
from inventario.config import ErrorConfiguracion, cargar_configuracion
from inventario.datos_demo import USUARIOS_DEMO, sembrar_datos_demo
from tests.conftest import CLAVE_PRUEBA, verificar_formato_error


def test_configuracion_exige_clave_jwt_fuera_de_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("INVENTARIO_CLAVE_JWT", raising=False)
    with pytest.raises(ErrorConfiguracion, match="INVENTARIO_CLAVE_JWT"):
        cargar_configuracion(modo_demo=False)

    # El CLI también debe negarse a arrancar con código de salida 1
    assert cli_main([]) == 1

    # Clave demasiado corta fuera de demo también falla
    monkeypatch.setenv("INVENTARIO_CLAVE_JWT", "corta")
    with pytest.raises(ErrorConfiguracion, match="16"):
        cargar_configuracion(modo_demo=False)

    # Con modo_demo=True sin variable definida genera una clave aleatoria distinta en cada arranque
    monkeypatch.delenv("INVENTARIO_CLAVE_JWT", raising=False)
    cfg_demo1 = cargar_configuracion(modo_demo=True)
    cfg_demo2 = cargar_configuracion(modo_demo=True)
    assert cfg_demo1.modo_demo is True
    assert len(cfg_demo1.clave_jwt) >= 32
    assert cfg_demo1.clave_jwt != cfg_demo2.clave_jwt


def test_salud_y_claves_foraneas_activas(cliente: TestClient, bd_temporal: Path) -> None:
    resp = cliente.get("/salud")
    assert resp.status_code == 200
    datos = resp.json()
    assert datos["estado"] == "ok"
    assert datos["base_datos"] == "ok"
    assert datos["esquema_version"] == 1

    conexion = abrir_conexion(bd_temporal)
    try:
        assert conexion.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conexion.execute("PRAGMA user_version").fetchone()[0] == 1
    finally:
        conexion.close()


def test_ruta_inexistente_y_metodo_no_permitido_en_espanol(cliente: TestClient) -> None:
    r404 = cliente.get("/ruta-que-no-existe")
    err404 = verificar_formato_error(r404, 404)
    assert err404["codigo"] == "NO_ENCONTRADO"
    assert err404["mensaje"] != "Not Found"
    assert "no existe" in err404["mensaje"].lower()

    r405 = cliente.delete("/salud")
    err405 = verificar_formato_error(r405, 405)
    assert err405["codigo"] == "METODO_NO_PERMITIDO"
    assert err405["mensaje"] != "Method Not Allowed"
    assert "no permitido" in err405["mensaje"].lower()


def test_demo_avisa_si_escucha_fuera_de_localhost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("INVENTARIO_CLAVE_JWT", raising=False)
    monkeypatch.setattr(modulo_cli.uvicorn, "run", lambda *a, **kw: None)

    codigo = cli_main(["--demo", "--host", "0.0.0.0", "--bd", str(tmp_path / "demo_net.db")])
    assert codigo == 0
    salida_err = capsys.readouterr().err
    assert "AVISO DE SEGURIDAD" in salida_err
    assert "0.0.0.0" in salida_err


def test_cli_crear_admin_por_env_y_por_getpass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bd = tmp_path / "prod_cli.db"
    monkeypatch.delenv("INVENTARIO_CLAVE_JWT", raising=False)
    monkeypatch.setenv("INVENTARIO_ADMIN_CONTRASENA", "AdminProd2026!")

    # Crear primer admin usando INVENTARIO_ADMIN_CONTRASENA (sin exigir INVENTARIO_CLAVE_JWT)
    assert cli_main(["crear-admin", "--bd", str(bd), "--usuario", "jefe"]) == 0
    # Duplicado debe fallar con código 1
    assert cli_main(["crear-admin", "--bd", str(bd), "--usuario", "jefe"]) == 1

    # Crear segundo admin mediante getpass interactivo
    monkeypatch.delenv("INVENTARIO_ADMIN_CONTRASENA", raising=False)
    respuestas_desiguales = iter(["ClaveUno2026!", "ClaveDos2026!"])
    monkeypatch.setattr(modulo_cli.getpass, "getpass", lambda _prompt="": next(respuestas_desiguales))
    assert cli_main(["crear-admin", "--bd", str(bd), "--usuario", "segundo"]) == 1

    respuestas_iguales = iter(["ClaveSegunda2026!", "ClaveSegunda2026!"])
    monkeypatch.setattr(modulo_cli.getpass, "getpass", lambda _prompt="": next(respuestas_iguales))
    assert cli_main(["crear-admin", "--bd", str(bd), "--usuario", "segundo"]) == 0

    # Ambos admins pueden iniciar sesión en la app real
    app = crear_app(ruta_bd=bd, clave_jwt=CLAVE_PRUEBA)
    with TestClient(app) as c:
        r1 = c.post("/auth/token", data={"username": "jefe", "password": "AdminProd2026!"})
        assert r1.status_code == 200
        assert r1.json()["rol"] == "admin"
        r2 = c.post("/auth/token", data={"username": "segundo", "password": "ClaveSegunda2026!"})
        assert r2.status_code == 200
        assert r2.json()["rol"] == "admin"


def test_creacion_automatica_admin_al_arrancar_si_bd_vacia(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bd = tmp_path / "docker_auto.db"
    monkeypatch.setenv("INVENTARIO_ADMIN_USUARIO", "admin_inicial")
    monkeypatch.setenv("INVENTARIO_ADMIN_CONTRASENA", "ContrasenaSegura2026!")

    app1 = crear_app(ruta_bd=bd, clave_jwt=CLAVE_PRUEBA)
    with TestClient(app1) as c:
        r_ok = c.post(
            "/auth/token",
            data={"username": "admin_inicial", "password": "ContrasenaSegura2026!"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["rol"] == "admin"

    # Al reiniciar con otra variable, no debe crear otro admin porque ya hay usuarios
    monkeypatch.setenv("INVENTARIO_ADMIN_USUARIO", "otro_admin")
    monkeypatch.setenv("INVENTARIO_ADMIN_CONTRASENA", "OtraClaveSegura2026!")
    app2 = crear_app(ruta_bd=bd, clave_jwt=CLAVE_PRUEBA)
    with TestClient(app2) as c:
        r_no = c.post(
            "/auth/token",
            data={"username": "otro_admin", "password": "OtraClaveSegura2026!"},
        )
        verificar_formato_error(r_no, 401)

    # En base vacía con contraseña inválida (<8 caracteres) debe fallar con ErrorConfiguracion
    bd_invalida = tmp_path / "docker_invalida.db"
    monkeypatch.setenv("INVENTARIO_ADMIN_USUARIO", "admin")
    monkeypatch.setenv("INVENTARIO_ADMIN_CONTRASENA", "corta")
    with pytest.raises(ErrorConfiguracion, match="administrador inicial"):
        crear_app(ruta_bd=bd_invalida, clave_jwt=CLAVE_PRUEBA)


def test_sembrar_datos_demo_consistencia_completa(tmp_path: Path) -> None:
    bd_demo = tmp_path / "demo.db"
    resumen = sembrar_datos_demo(bd_demo)
    assert resumen["usuarios"] == 3
    assert resumen["proveedores"] == 3
    assert resumen["productos"] == 40
    assert resumen["movimientos"] >= 80
    assert resumen["bajo_minimo"] >= 5

    # Ejecutar de nuevo sin reiniciar conserva el estado de forma idempotente
    resumen2 = sembrar_datos_demo(bd_demo)
    assert resumen2 == resumen

    # Verificar que el stock de cada producto coincide exactamente con la suma de sus movimientos
    conexion = abrir_conexion(bd_demo)
    try:
        descuadres = conexion.execute(
            """
            SELECT p.sku, p.stock,
                   SUM(CASE WHEN m.tipo = 'salida' THEN -m.cantidad ELSE m.cantidad END) AS suma
            FROM productos p
            JOIN movimientos m ON m.producto_id = p.id
            GROUP BY p.id
            HAVING p.stock != suma
            """
        ).fetchall()
        assert descuadres == []
    finally:
        conexion.close()

    # Todos los usuarios demo pueden iniciar sesión en la app en modo demo
    app_demo = crear_app(ruta_bd=bd_demo, modo_demo=True)
    with TestClient(app_demo) as c:
        for cred in USUARIOS_DEMO:
            r = c.post("/auth/token", data={"username": cred.usuario, "password": cred.contrasena})
            assert r.status_code == 200
            assert r.json()["rol"] == cred.rol


def _volcar_bd(ruta: Path) -> list[str]:
    conexion = abrir_conexion(ruta)
    try:
        return list(conexion.iterdump())
    finally:
        conexion.close()


def test_demo_ignora_inventario_bd_y_no_toca_produccion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bd_produccion = tmp_path / "produccion.db"
    crear_admin_inicial(bd_produccion, usuario="jefe", contrasena="ClaveReal2026!")
    antes = _volcar_bd(bd_produccion)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("INVENTARIO_BD", str(bd_produccion))
    monkeypatch.setattr(modulo_cli.uvicorn, "run", lambda *a, **kw: None)

    assert cli_main(["--demo", "--reiniciar-demo"]) == 0
    assert _volcar_bd(bd_produccion) == antes
    assert (tmp_path / "inventario_demo.db").exists()

    # Fuera de demo, INVENTARIO_BD se sigue respetando
    assert cargar_configuracion(clave_jwt=CLAVE_PRUEBA).ruta_bd == str(bd_produccion)


@pytest.mark.parametrize("usuario", ["jefe", "admin"])
def test_reiniciar_demo_rechaza_base_ajena(
    usuario: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    bd_real = tmp_path / "real.db"
    crear_admin_inicial(bd_real, usuario=usuario, contrasena="ClaveReal2026!")
    antes = _volcar_bd(bd_real)
    monkeypatch.setattr(modulo_cli.uvicorn, "run", lambda *a, **kw: None)

    assert cli_main(["--demo", "--reiniciar-demo", "--bd", str(bd_real)]) == 1
    assert "no son de la demostración" in capsys.readouterr().err
    assert _volcar_bd(bd_real) == antes


def test_demo_rechaza_catalogo_sin_usuarios_y_reinicia_base_demo(tmp_path: Path) -> None:
    # Un catálogo cargado antes de crear usuarios tampoco debe recibir las cuentas demo
    bd_catalogo = tmp_path / "catalogo.db"
    inicializar_bd(bd_catalogo)
    conexion = abrir_conexion(bd_catalogo)
    try:
        conexion.execute("INSERT INTO categorias (nombre) VALUES ('Categoría real')")
    finally:
        conexion.close()
    antes = _volcar_bd(bd_catalogo)
    for reiniciar in (False, True):
        with pytest.raises(ErrorConfiguracion, match="no son de la demostración"):
            sembrar_datos_demo(bd_catalogo, reiniciar=reiniciar)
    assert _volcar_bd(bd_catalogo) == antes

    # Una base de demo legítima sí se puede reiniciar
    bd_demo = tmp_path / "demo.db"
    resumen = sembrar_datos_demo(bd_demo)
    assert sembrar_datos_demo(bd_demo, reiniciar=True) == resumen


def test_esquema_openapi_completo(app_prueba) -> None:
    esquema = app_prueba.openapi()
    assert esquema["info"]["title"].startswith("Inventario API")
    etiquetas = {tag["name"] for tag in esquema["tags"]}
    assert {
        "Salud",
        "Autenticación",
        "Usuarios",
        "Categorías",
        "Proveedores",
        "Productos",
        "Movimientos",
        "Reportes",
    }.issubset(etiquetas)
    assert "OAuth2PasswordBearer" in esquema["components"]["securitySchemes"]
    assert "/productos" in esquema["paths"]
    assert "/movimientos" in esquema["paths"]
    assert "/reportes/valor-inventario" in esquema["paths"]
    assert "/reportes/bajo-minimo" in esquema["paths"]
    assert "/salud" in esquema["paths"]
