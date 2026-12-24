# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Punto de entrada CLI: `python -m inventario [--demo | crear-admin]`."""

from __future__ import annotations

import argparse
import getpass
import os
import sys

import uvicorn

from inventario.app import crear_admin_inicial, crear_app
from inventario.config import ErrorConfiguracion, cargar_configuracion
from inventario.datos_demo import USUARIOS_DEMO, sembrar_datos_demo

_HOSTS_LOCALES = {"127.0.0.1", "localhost", "::1"}


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m inventario",
        description="Servidor y utilidades CLI de la API REST de inventario de ferretería.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Crea una base de demostración con datos ficticios y arranca en modo demo.",
    )
    parser.add_argument(
        "--reiniciar-demo",
        action="store_true",
        help="Con --demo, regenera los datos ficticios desde cero.",
    )
    parser.add_argument(
        "--bd",
        default=None,
        help=(
            "Ruta al archivo SQLite (anula INVENTARIO_BD). "
            "Con --demo se ignora INVENTARIO_BD y se usa inventario_demo.db."
        ),
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("INVENTARIO_HOST", "127.0.0.1"),
        help="Interfaz de escucha (por defecto 127.0.0.1).",
    )
    parser.add_argument(
        "--puerto",
        "--port",
        dest="puerto",
        type=int,
        default=int(os.environ.get("INVENTARIO_PUERTO", "8000")),
        help="Puerto HTTP (por defecto 8000).",
    )

    subcomandos = parser.add_subparsers(dest="comando")
    p_admin = subcomandos.add_parser(
        "crear-admin",
        help="Crea un usuario administrador en la base SQLite.",
        description=(
            "Crea un usuario con rol 'admin'. Lee la contraseña de INVENTARIO_ADMIN_CONTRASENA "
            "si está definida o la solicita de forma interactiva."
        ),
    )
    p_admin.add_argument(
        "--usuario",
        default=None,
        help="Nombre de usuario administrador (por defecto INVENTARIO_ADMIN_USUARIO o 'admin').",
    )
    p_admin.add_argument(
        "--nombre",
        default=None,
        help="Nombre visible del administrador (por defecto 'Administrador').",
    )
    p_admin.add_argument(
        "--bd",
        dest="bd_admin",
        default=None,
        help="Ruta al archivo SQLite (anula INVENTARIO_BD).",
    )
    return parser


def _ejecutar_crear_admin(args: argparse.Namespace) -> int:
    ruta_bd = args.bd_admin or args.bd or os.environ.get("INVENTARIO_BD", "inventario.db")
    usuario = (args.usuario or os.environ.get("INVENTARIO_ADMIN_USUARIO") or "admin").strip()
    nombre = (
        args.nombre or os.environ.get("INVENTARIO_ADMIN_NOMBRE") or "Administrador"
    ).strip()

    contrasena = os.environ.get("INVENTARIO_ADMIN_CONTRASENA", "")
    if not contrasena:
        try:
            contrasena = getpass.getpass(
                f"Contraseña para '{usuario}' (mínimo 8 caracteres): "
            )
            confirmacion = getpass.getpass("Confirmar contraseña: ")
        except (EOFError, KeyboardInterrupt):
            print("\nOperación cancelada.", file=sys.stderr)
            return 1
        if contrasena != confirmacion:
            print("Error: las contraseñas no coinciden.", file=sys.stderr)
            return 1

    try:
        crear_admin_inicial(
            ruta_bd,
            usuario=usuario,
            contrasena=contrasena,
            nombre=nombre,
            solo_si_vacio=False,
        )
    except ValueError as exc:
        print(f"Error al crear administrador: {exc}", file=sys.stderr)
        return 1

    print(f"Administrador '{usuario}' creado correctamente en '{ruta_bd}'.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    if args.comando == "crear-admin":
        return _ejecutar_crear_admin(args)

    try:
        config = cargar_configuracion(ruta_bd=args.bd, modo_demo=args.demo)
    except ErrorConfiguracion as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    if args.demo:
        if args.host not in _HOSTS_LOCALES:
            print(
                f"AVISO DE SEGURIDAD: El modo demo está escuchando en '{args.host}' "
                "con credenciales públicas de demostración. Usa 127.0.0.1 salvo en redes aisladas.",
                file=sys.stderr,
            )
        try:
            resumen = sembrar_datos_demo(config.ruta_bd, reiniciar=args.reiniciar_demo)
        except ErrorConfiguracion as exc:
            print(f"Error de configuración: {exc}", file=sys.stderr)
            return 1
        print("=" * 68)
        print("  INVENTARIO API — MODO DEMOSTRACIÓN (SOLO PARA DEMO)")
        print("=" * 68)
        print(f"  Base SQLite : {config.ruta_bd}")
        print(
            f"  Datos       : {resumen['productos']} productos, "
            f"{resumen['categorias']} categorías, "
            f"{resumen['proveedores']} proveedores, "
            f"{resumen['movimientos']} movimientos "
            f"({resumen['bajo_minimo']} bajo mínimo)"
        )
        print("  Usuarios (SOLO PARA DEMO):")
        for cred in USUARIOS_DEMO:
            print(f"    - {cred.usuario:<10} / {cred.contrasena:<20} (rol: {cred.rol})")
        print(f"  Documentación Swagger : http://{args.host}:{args.puerto}/docs")
        print(f"  Estado del servicio   : http://{args.host}:{args.puerto}/salud")
        print("=" * 68)

    try:
        app = crear_app(
            ruta_bd=config.ruta_bd,
            clave_jwt=config.clave_jwt,
            origenes_cors=config.origenes_cors,
            modo_demo=args.demo,
        )
    except ErrorConfiguracion as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    uvicorn.run(app, host=args.host, port=args.puerto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
