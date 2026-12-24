# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Generador de datos ficticios de ferretería para el modo demostración."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from inventario.bd import abrir_conexion, inicializar_bd, transaccion
from inventario.config import ErrorConfiguracion
from inventario.seguridad import hashear_contrasena


@dataclass(frozen=True)
class CredencialDemo:
    """Usuario de demostración (SOLO PARA DEMO)."""

    usuario: str
    contrasena: str
    nombre: str
    rol: str


USUARIOS_DEMO: tuple[CredencialDemo, ...] = (
    CredencialDemo("admin", "DemoAdmin2026!", "Administración Demo", "admin"),
    CredencialDemo("encargado", "DemoEncargado2026!", "Encargado de Almacén Demo", "encargado"),
    CredencialDemo("lectura", "DemoLectura2026!", "Consulta de Inventario Demo", "lectura"),
)

_CATEGORIAS_DEMO: tuple[tuple[str, str], ...] = (
    ("Herramientas manuales", "Martillos, llaves, desarmadores, pinzas y flexómetros."),
    ("Herramientas eléctricas", "Taladros, esmeriladoras, sierras y accesorios."),
    ("Tornillería y fijación", "Tornillos, taquetes, clavos, pijas y rondanas."),
    ("Plomería", "Tubería, llaves de paso, conexiones PVC/CPVC y selladores."),
    ("Electricidad", "Cableado, contactos, apagadores, cinta aislante y lámparas."),
    ("Pintura y acabados", "Pinturas vinílicas, brochas, rodillos, lijas y solventes."),
    ("Seguridad industrial", "Guantes, lentes protectores, cascos y mascarillas."),
)

_PROVEEDORES_DEMO: tuple[tuple[str, str, str, str], ...] = (
    (
        "Distribuidora Ferretera del Sureste",
        "Mesa de Pedidos Mayoreo",
        "800-555-0140",
        "Entregas martes y viernes en almacén central.",
    ),
    (
        "Aceros y Tornillos Industriales S.A.",
        "Atención a Ferreterías",
        "800-555-0192",
        "Empaques por caja de 100 y 500 piezas.",
    ),
    (
        "Suministros Eléctricos Peninsulares",
        "Ventas Técnicas",
        "800-555-0175",
        "Garantía directa en equipos y material eléctrico.",
    ),
)

# (sku, nombre, descripcion, categoria, proveedor, precio_centavos, stock_minimo, entrada_ini, salida_total, ajuste)
_PRODUCTOS_DEMO: tuple[
    tuple[str, str, str, str, str, int, int, int, int, int], ...
] = (
    # Herramientas manuales (7)
    ("HER-MAR-016", "Martillo de uña curva 16 oz", "Mango de fibra de vidrio antiderrapante.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 18500, 8, 22, 10, 0),
    ("HER-DES-006", "Juego de desarmadores 6 piezas", "Punta plana y cruz en acero cromo-vanadio.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 24900, 6, 15, 7, 0),
    ("HER-PIN-008", "Pinza de electricista 8 pulgadas", "Mango aislado para uso general.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 16200, 6, 14, 11, 0),  # stock 3 < 6
    ("HER-LLA-010", "Llave perica ajustable 10 pulgadas", "Apertura graduada en milímetros.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 21500, 5, 12, 4, 0),
    ("HER-FLE-005", "Flexómetro retráctil 5 metros", "Cinta metálica con freno y clip.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 9800, 12, 30, 14, -1),
    ("HER-NIV-024", "Nivel de burbuja aluminio 24 pulgadas", "Tres gotas de precisión horizontal y vertical.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 27500, 4, 10, 4, 0),
    ("HER-ARC-012", "Arco con segueta bimetal 12 pulgadas", "Bastidor tubular reforzado con tensor.", "Herramientas manuales", "Distribuidora Ferretera del Sureste", 14500, 6, 12, 8, 0),  # stock 4 < 6
    # Herramientas eléctricas (5)
    ("ELH-TAL-650", "Taladro rotomartillo 1/2 pulgada 650 W", "Velocidad variable y reversa.", "Herramientas eléctricas", "Suministros Eléctricos Peninsulares", 149000, 3, 8, 3, 0),
    ("ELH-ESM-850", "Esmeriladora angular 4-1/2 pulgadas 850 W", "Guarda protectora y mango auxiliar.", "Herramientas eléctricas", "Suministros Eléctricos Peninsulares", 128500, 3, 6, 4, 0),  # stock 2 < 3
    ("ELH-CAL-500", "Sierra caladora 500 W", "Corte en madera y lámina delgada.", "Herramientas eléctricas", "Suministros Eléctricos Peninsulares", 136000, 2, 5, 2, 0),
    ("ELH-LIJ-250", "Lijadora orbital 1/4 de hoja 250 W", "Incluye bolsa recolectora de polvo.", "Herramientas eléctricas", "Suministros Eléctricos Peninsulares", 94500, 3, 7, 3, 0),
    ("ELH-DIS-045", "Disco de corte metal 4-1/2 pulgadas", "Disco abrasivo delgado de 1 mm.", "Herramientas eléctricas", "Aceros y Tornillos Industriales S.A.", 2400, 30, 80, 35, 0),
    # Tornillería y fijación (7)
    ("TOR-PIJ-010", "Caja pija punta broca 8x1 (100 pzas)", "Acero galvanizado cabeza hexagonal.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 7800, 15, 40, 18, 0),
    ("TOR-TAQ-014", "Bolsa taquete plástico 1/4 (100 pzas)", "Fijación ligera en muro y concreto.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 4600, 20, 50, 22, 0),
    ("TOR-CLA-025", "Clavo con cabeza 2-1/2 pulgadas (kg)", "Acero pulido para carpintería y cimbra.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 6200, 20, 45, 31, 0),  # stock 14 < 20
    ("TOR-TOR-038", "Tornillo hexagonal 3/8x2 galvanizado (50 pzas)", "Rosca estándar con tuerca incluida.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 19500, 8, 20, 8, 0),
    ("TOR-RON-038", "Rondana plana 3/8 galvanizada (100 pzas)", "Uso estructural y montaje general.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 5400, 12, 28, 10, 0),
    ("TOR-EXP-038", "Taquete expansivo metálico 3/8x3 (10 pzas)", "Anclaje de carga media en concreto.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 13200, 10, 24, 9, 0),
    ("TOR-REM-018", "Remache de aluminio 1/8x1/2 (100 pzas)", "Cabeza alomada para perfiles ligeros.", "Tornillería y fijación", "Aceros y Tornillos Industriales S.A.", 5900, 12, 25, 11, 2),
    # Plomería (6)
    ("PLO-TUB-050", "Tubo PVC hidráulico 1/2 pulgada (3 m)", "Cédula 40 presión de agua fría.", "Plomería", "Distribuidora Ferretera del Sureste", 8900, 15, 36, 16, 0),
    ("PLO-COD-050", "Codo PVC 90 grados 1/2 pulgada", "Conexión cementar cédula 40.", "Plomería", "Distribuidora Ferretera del Sureste", 950, 40, 110, 48, 0),
    ("PLO-LLA-050", "Llave de paso esfera 1/2 pulgada latón", "Cierre rápido de cuarto de vuelta.", "Plomería", "Distribuidora Ferretera del Sureste", 14800, 10, 22, 15, 0),  # stock 7 < 10
    ("PLO-CIN-001", "Cinta teflón 1/2 pulgada x 12 m", "Sellado de roscas hidráulicas.", "Plomería", "Distribuidora Ferretera del Sureste", 1850, 25, 60, 46, 0),  # stock 14 < 25
    ("PLO-MAN-050", "Manguera flexible lavabo 40 cm", "Trenzado de acero inoxidable 1/2x1/2.", "Plomería", "Distribuidora Ferretera del Sureste", 7900, 12, 26, 10, 0),
    ("PLO-PEG-250", "Cemento solvente PVC 250 ml", "Aplicador integrado para tubería PVC.", "Plomería", "Distribuidora Ferretera del Sureste", 11200, 8, 18, 7, 0),
    # Electricidad (6)
    ("ELE-CAB-012", "Cable THW calibre 12 AWG (rollo 100 m)", "Cobre 100% aislamiento antiflama.", "Electricidad", "Suministros Eléctricos Peninsulares", 168000, 4, 10, 4, 0),
    ("ELE-CON-002", "Contacto dúplex aterrizado con placa", "15 A / 127 V acabado blanco.", "Electricidad", "Suministros Eléctricos Peninsulares", 5800, 20, 48, 22, 0),
    ("ELE-APA-001", "Apagador sencillo con placa", "10 A / 127 V instalación empotrada.", "Electricidad", "Suministros Eléctricos Peninsulares", 4900, 20, 45, 20, 0),
    ("ELE-AIS-018", "Cinta aislante negra 19 mm x 18 m", "PVC autoextinguible uso eléctrico.", "Electricidad", "Suministros Eléctricos Peninsulares", 2900, 25, 55, 38, 0),  # stock 17 < 25
    ("ELE-FOC-012", "Foco LED bulbo 12 W luz fría", "Base E26 ahorro energético.", "Electricidad", "Suministros Eléctricos Peninsulares", 4200, 20, 50, 24, 0),
    ("ELE-EXT-010", "Extensión eléctrica uso rudo 10 m", "Calibre 16 con clavija reforzada.", "Electricidad", "Suministros Eléctricos Peninsulares", 28900, 6, 14, 5, 0),
    # Pintura y acabados (5)
    ("PIN-VIN-004", "Pintura vinílica blanca mate 4 L", "Lavable para interiores y exteriores.", "Pintura y acabados", "Distribuidora Ferretera del Sureste", 41500, 8, 20, 9, 0),
    ("PIN-BRO-003", "Brocha cerda natural 3 pulgadas", "Mango de madera barnizado.", "Pintura y acabados", "Distribuidora Ferretera del Sureste", 6400, 15, 34, 14, 0),
    ("PIN-ROD-009", "Rodillo felpa 9 pulgadas con maneral", "Para superficies lisas y semi-rugosas.", "Pintura y acabados", "Distribuidora Ferretera del Sureste", 11800, 10, 24, 11, 0),
    ("PIN-LIJ-120", "Lija de agua grano 120 (hoja)", "Carburo de silicio para acabado fino.", "Pintura y acabados", "Distribuidora Ferretera del Sureste", 1400, 40, 90, 40, 0),
    ("PIN-SEL-004", "Sellador acrílico concentrado 4 L", "Prepara muros antes de aplicar pintura.", "Pintura y acabados", "Distribuidora Ferretera del Sureste", 34900, 6, 14, 5, 0),
    # Seguridad industrial (4)
    ("SEG-GUA-009", "Guante de carnaza reforzado talla G", "Protección mecánica en manejo de carga.", "Seguridad industrial", "Aceros y Tornillos Industriales S.A.", 6800, 15, 36, 16, 0),
    ("SEG-LEN-001", "Lente de seguridad transparente", "Policarbonato con protección lateral.", "Seguridad industrial", "Aceros y Tornillos Industriales S.A.", 4500, 15, 32, 22, 0),  # stock 10 < 15
    ("SEG-CAS-001", "Casco de seguridad dieléctrico", "Suspensión ajustable de 4 puntos.", "Seguridad industrial", "Aceros y Tornillos Industriales S.A.", 19800, 6, 14, 5, 0),
    ("SEG-MAS-010", "Mascarilla contra polvo N95 (paquete 5)", "Clip nasal metálico y doble elástico.", "Seguridad industrial", "Aceros y Tornillos Industriales S.A.", 14900, 10, 22, 10, -1),
)


def _iso_desplazado(base: datetime, *, dias: int, horas: int) -> str:
    return (base - timedelta(days=dias, hours=horas)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _exigir_base_vacia_o_demo(conexion: sqlite3.Connection, ruta_bd: str | Path) -> None:
    """Impide sembrar o reiniciar una base que contenga datos ajenos a la demo.

    Se comparan usuario, nombre y rol: una base real también puede tener un usuario 'admin'.
    """
    usuarios = {
        (fila["usuario"], fila["nombre"], fila["rol"])
        for fila in conexion.execute("SELECT usuario, nombre, rol FROM usuarios")
    }
    if usuarios:
        es_segura = usuarios == {(c.usuario, c.nombre, c.rol) for c in USUARIOS_DEMO}
    else:
        es_segura = not conexion.execute(
            "SELECT EXISTS(SELECT 1 FROM categorias) OR EXISTS(SELECT 1 FROM proveedores)"
        ).fetchone()[0]

    if not es_segura:
        raise ErrorConfiguracion(
            f"La base '{ruta_bd}' contiene datos que no son de la demostración y no se "
            "modificará. Usa otra ruta con --bd o borra el archivo manualmente."
        )


def sembrar_datos_demo(ruta_bd: str | Path, *, reiniciar: bool = False) -> dict[str, int]:
    """Crea datos de demostración de la ferretería en SQLite.

    Si ya existen usuarios y `reiniciar` es False, conserva los datos actuales.
    Lanza ErrorConfiguracion si tendría que escribir en una base que no es de demo.
    """
    inicializar_bd(ruta_bd)
    conexion = abrir_conexion(ruta_bd)
    try:
        cantidad_usuarios = int(
            conexion.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        )
        if cantidad_usuarios > 0 and not reiniciar:
            return {
                "usuarios": cantidad_usuarios,
                "categorias": int(conexion.execute("SELECT COUNT(*) FROM categorias").fetchone()[0]),
                "proveedores": int(conexion.execute("SELECT COUNT(*) FROM proveedores").fetchone()[0]),
                "productos": int(conexion.execute("SELECT COUNT(*) FROM productos").fetchone()[0]),
                "movimientos": int(conexion.execute("SELECT COUNT(*) FROM movimientos").fetchone()[0]),
                "bajo_minimo": int(
                    conexion.execute(
                        "SELECT COUNT(*) FROM productos WHERE activo = 1 AND stock < stock_minimo"
                    ).fetchone()[0]
                ),
            }

        ahora = datetime.now(UTC)
        fecha_base = _iso_desplazado(ahora, dias=12, horas=2)

        with transaccion(conexion, inmediata=True):
            _exigir_base_vacia_o_demo(conexion, ruta_bd)
            if reiniciar:
                conexion.execute("DELETE FROM movimientos")
                conexion.execute("DELETE FROM productos")
                conexion.execute("DELETE FROM proveedores")
                conexion.execute("DELETE FROM categorias")
                conexion.execute("DELETE FROM usuarios")

            usuarios_ids: dict[str, int] = {}
            for cred in USUARIOS_DEMO:
                cur = conexion.execute(
                    """
                    INSERT INTO usuarios (usuario, nombre, rol, hash_contrasena, activo, creado_en)
                    VALUES (?, ?, ?, ?, 1, ?)
                    """,
                    (
                        cred.usuario,
                        cred.nombre,
                        cred.rol,
                        hashear_contrasena(cred.contrasena),
                        fecha_base,
                    ),
                )
                usuarios_ids[cred.usuario] = int(cur.lastrowid)

            categorias_ids: dict[str, int] = {}
            for nombre, desc in _CATEGORIAS_DEMO:
                cur = conexion.execute(
                    "INSERT INTO categorias (nombre, descripcion) VALUES (?, ?)",
                    (nombre, desc),
                )
                categorias_ids[nombre] = int(cur.lastrowid)

            proveedores_ids: dict[str, int] = {}
            for nombre, contacto, telefono, notas in _PROVEEDORES_DEMO:
                cur = conexion.execute(
                    """
                    INSERT INTO proveedores (nombre, contacto, telefono, notas)
                    VALUES (?, ?, ?, ?)
                    """,
                    (nombre, contacto, telefono, notas),
                )
                proveedores_ids[nombre] = int(cur.lastrowid)

            admin_id = usuarios_ids["admin"]
            encargado_id = usuarios_ids["encargado"]
            total_movimientos = 0

            for indice, prod in enumerate(_PRODUCTOS_DEMO):
                (
                    sku,
                    nombre,
                    desc,
                    cat_nombre,
                    prov_nombre,
                    precio_centavos,
                    stock_minimo,
                    entrada_ini,
                    salida_total,
                    ajuste,
                ) = prod

                cur = conexion.execute(
                    """
                    INSERT INTO productos (
                        sku, nombre, descripcion, categoria_id, proveedor_id,
                        precio_centavos, stock, stock_minimo, activo, creado_en, actualizado_en
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 0, ?, 1, ?, ?)
                    """,
                    (
                        sku,
                        nombre,
                        desc,
                        categorias_ids[cat_nombre],
                        proveedores_ids[prov_nombre],
                        precio_centavos,
                        stock_minimo,
                        fecha_base,
                        fecha_base,
                    ),
                )
                producto_id = int(cur.lastrowid)

                # 1. Entrada inicial de surtido (hace 8 a 10 días)
                stock_actual = 0
                fecha_entrada = _iso_desplazado(ahora, dias=8 + (indice % 3), horas=indice % 6)
                stock_nuevo = stock_actual + entrada_ini
                conexion.execute(
                    """
                    INSERT INTO movimientos (
                        producto_id, usuario_id, tipo, cantidad,
                        stock_anterior, stock_posterior, motivo, fecha_utc
                    )
                    VALUES (?, ?, 'entrada', ?, ?, ?, ?, ?)
                    """,
                    (
                        producto_id,
                        admin_id,
                        entrada_ini,
                        stock_actual,
                        stock_nuevo,
                        f"Recepción inicial de proveedor - folio ENT-{1001 + indice}",
                        fecha_entrada,
                    ),
                )
                stock_actual = stock_nuevo
                total_movimientos += 1

                # 2. Dos salidas de mostrador repartidas en distintos días
                primera_salida = salida_total // 2
                segunda_salida = salida_total - primera_salida

                if primera_salida > 0:
                    fecha_sal1 = _iso_desplazado(ahora, dias=4 + (indice % 3), horas=(indice * 2) % 8)
                    stock_nuevo = stock_actual - primera_salida
                    conexion.execute(
                        """
                        INSERT INTO movimientos (
                            producto_id, usuario_id, tipo, cantidad,
                            stock_anterior, stock_posterior, motivo, fecha_utc
                        )
                        VALUES (?, ?, 'salida', ?, ?, ?, ?, ?)
                        """,
                        (
                            producto_id,
                            encargado_id,
                            primera_salida,
                            stock_actual,
                            stock_nuevo,
                            f"Venta mostrador - nota VTA-{2100 + indice}",
                            fecha_sal1,
                        ),
                    )
                    stock_actual = stock_nuevo
                    total_movimientos += 1

                if segunda_salida > 0:
                    fecha_sal2 = _iso_desplazado(ahora, dias=1 + (indice % 2), horas=indice % 5)
                    stock_nuevo = stock_actual - segunda_salida
                    conexion.execute(
                        """
                        INSERT INTO movimientos (
                            producto_id, usuario_id, tipo, cantidad,
                            stock_anterior, stock_posterior, motivo, fecha_utc
                        )
                        VALUES (?, ?, 'salida', ?, ?, ?, ?, ?)
                        """,
                        (
                            producto_id,
                            encargado_id,
                            segunda_salida,
                            stock_actual,
                            stock_nuevo,
                            f"Pedido de obra - nota VTA-{2400 + indice}",
                            fecha_sal2,
                        ),
                    )
                    stock_actual = stock_nuevo
                    total_movimientos += 1

                # 3. Ajuste de inventario físico (si aplica)
                if ajuste != 0:
                    fecha_ajuste = _iso_desplazado(ahora, dias=0, horas=2 + (indice % 4))
                    stock_nuevo = stock_actual + ajuste
                    motivo_ajuste = (
                        "Conteo físico semanal: sobrante localizado en anaquel"
                        if ajuste > 0
                        else "Conteo físico semanal: merma por empaque dañado"
                    )
                    conexion.execute(
                        """
                        INSERT INTO movimientos (
                            producto_id, usuario_id, tipo, cantidad,
                            stock_anterior, stock_posterior, motivo, fecha_utc
                        )
                        VALUES (?, ?, 'ajuste', ?, ?, ?, ?, ?)
                        """,
                        (
                            producto_id,
                            encargado_id,
                            ajuste,
                            stock_actual,
                            stock_nuevo,
                            motivo_ajuste,
                            fecha_ajuste,
                        ),
                    )
                    stock_actual = stock_nuevo
                    total_movimientos += 1

                ultima_fecha = _iso_desplazado(ahora, dias=0, horas=1)
                conexion.execute(
                    "UPDATE productos SET stock = ?, actualizado_en = ? WHERE id = ?",
                    (stock_actual, ultima_fecha, producto_id),
                )

            bajo_minimo = int(
                conexion.execute(
                    "SELECT COUNT(*) FROM productos WHERE activo = 1 AND stock < stock_minimo"
                ).fetchone()[0]
            )

        return {
            "usuarios": len(USUARIOS_DEMO),
            "categorias": len(_CATEGORIAS_DEMO),
            "proveedores": len(_PROVEEDORES_DEMO),
            "productos": len(_PRODUCTOS_DEMO),
            "movimientos": total_movimientos,
            "bajo_minimo": bajo_minimo,
        }
    finally:
        conexion.close()
