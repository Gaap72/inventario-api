# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Esquemas Pydantic v2 para solicitudes y respuestas con documentación OpenAPI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RolUsuario = Literal["admin", "encargado", "lectura"]
TipoMovimiento = Literal["entrada", "salida", "ajuste"]

MAX_ID_ENTERO = 2**63 - 1
MAX_PRECIO_CENTAVOS = 100_000_000  # $1,000,000.00 en centavos
MAX_CANTIDAD = 1_000_000
MAX_STOCK = 10_000_000


def _quitar_espacios(valor: object) -> object:
    """Recorta el texto antes de validar longitudes; deja intacto cualquier otro tipo."""
    return valor.strip() if isinstance(valor, str) else valor


# --- Errores y salud ---


class DetalleError(BaseModel):
    """Información estructurada del error."""

    codigo: str = Field(
        description="Código identificador del error en mayúsculas.",
        examples=["NO_ENCONTRADO"],
    )
    mensaje: str = Field(
        description="Descripción clara del error en español.",
        examples=["El producto solicitado no existe."],
    )


class RespuestaError(BaseModel):
    """Formato uniforme para todos los errores de la API."""

    error: DetalleError


class RespuestaSalud(BaseModel):
    """Estado operativo del servicio y de la base de datos."""

    estado: Literal["ok"] = Field(description="Estado general de la API.", examples=["ok"])
    version: str = Field(description="Versión de la aplicación.", examples=["0.1.0"])
    base_datos: Literal["ok"] = Field(
        description="Estado de la conexión SQLite.", examples=["ok"]
    )
    esquema_version: int = Field(
        description="Versión del esquema SQLite (PRAGMA user_version).", examples=[1]
    )


# --- Autenticación y usuarios ---


class RespuestaToken(BaseModel):
    """Token JWT emitido tras autenticar con éxito."""

    access_token: str = Field(
        description="Token JWT firmado con HS256.",
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
    )
    token_type: Literal["bearer"] = Field(
        default="bearer",
        description="Tipo de token según OAuth2.",
        examples=["bearer"],
    )
    expira_en_segundos: int = Field(
        description="Vigencia del token en segundos (30 minutos).",
        examples=[1800],
    )
    rol: RolUsuario = Field(description="Rol asignado al usuario.", examples=["encargado"])


class UsuarioCrear(BaseModel):
    """Datos para registrar un nuevo usuario."""

    usuario: str = Field(
        min_length=3,
        max_length=40,
        pattern=r"^[a-zA-Z0-9._-]+$",
        description="Nombre de usuario único (letras, números, '.', '_' o '-').",
        examples=["carlos.ventas"],
    )
    nombre: str = Field(
        min_length=2,
        max_length=100,
        description="Nombre visible del usuario.",
        examples=["Carlos Méndez"],
    )
    rol: RolUsuario = Field(
        description="Rol del usuario: admin, encargado o lectura.",
        examples=["encargado"],
    )
    contrasena: str = Field(
        min_length=8,
        max_length=128,
        description="Contraseña en texto claro (mínimo 8 caracteres). Se almacena con scrypt.",
        examples=["ClaveSegura2026!"],
    )

    _limpiar_nombre = field_validator("nombre", mode="before")(_quitar_espacios)


class UsuarioActualizar(BaseModel):
    """Campos editables de un usuario existente."""

    nombre: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
        description="Nuevo nombre visible.",
        examples=["Carlos Méndez Ruiz"],
    )
    rol: RolUsuario | None = Field(
        default=None,
        description="Nuevo rol asignado.",
        examples=["lectura"],
    )
    contrasena: str | None = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Nueva contraseña (mínimo 8 caracteres).",
        examples=["NuevaClave2026!"],
    )
    activo: bool | None = Field(
        default=None,
        description="Habilita o deshabilita el acceso del usuario.",
        examples=[True],
    )

    _limpiar_nombre = field_validator("nombre", mode="before")(_quitar_espacios)


class UsuarioSalida(BaseModel):
    """Representación pública de un usuario (nunca incluye contraseña)."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Identificador único del usuario.", examples=[1])
    usuario: str = Field(description="Nombre de inicio de sesión.", examples=["admin"])
    nombre: str = Field(description="Nombre completo.", examples=["Administración General"])
    rol: RolUsuario = Field(description="Rol de permisos.", examples=["admin"])
    activo: bool = Field(description="Indica si la cuenta está activa.", examples=[True])
    creado_en: str = Field(
        description="Fecha de creación en UTC (ISO-8601).",
        examples=["2026-03-01T12:00:00Z"],
    )


# --- Categorías ---


class CategoriaEntrada(BaseModel):
    """Datos para crear o actualizar una categoría."""

    nombre: str = Field(
        min_length=2,
        max_length=80,
        description="Nombre único de la categoría.",
        examples=["Herramientas manuales"],
    )
    descripcion: str = Field(
        default="",
        max_length=300,
        description="Descripción breve de los artículos agrupados.",
        examples=["Martillos, desarmadores, llaves y pinzas de uso general."],
    )

    _limpiar_textos = field_validator("nombre", "descripcion", mode="before")(_quitar_espacios)


class CategoriaSalida(BaseModel):
    """Categoría registrada en el catálogo."""

    id: int = Field(description="Identificador de la categoría.", examples=[1])
    nombre: str = Field(description="Nombre de la categoría.", examples=["Plomería"])
    descripcion: str = Field(
        description="Descripción de la categoría.",
        examples=["Tubería, conexiones, llaves y selladores hidráulicos."],
    )


# --- Proveedores ---


class ProveedorEntrada(BaseModel):
    """Datos para crear o actualizar un proveedor."""

    nombre: str = Field(
        min_length=2,
        max_length=120,
        description="Razón social o nombre comercial único del proveedor.",
        examples=["Distribuidora Ferretera del Sureste"],
    )
    contacto: str = Field(
        default="",
        max_length=100,
        description="Persona o área de atención.",
        examples=["Departamento de Pedidos Mayoreo"],
    )
    telefono: str = Field(
        default="",
        max_length=30,
        description="Teléfono ficticio o de referencia comercial.",
        examples=["800-555-0140"],
    )
    notas: str = Field(
        default="",
        max_length=300,
        description="Condiciones de entrega o notas comerciales.",
        examples=["Entregas los martes y viernes; pedido mínimo sin recargo."],
    )

    _limpiar_textos = field_validator(
        "nombre", "contacto", "telefono", "notas", mode="before"
    )(_quitar_espacios)


class ProveedorSalida(BaseModel):
    """Proveedor registrado en el sistema."""

    id: int = Field(description="Identificador del proveedor.", examples=[1])
    nombre: str = Field(
        description="Nombre del proveedor.",
        examples=["Aceros y Tornillos Industriales S.A."],
    )
    contacto: str = Field(description="Contacto principal.", examples=["Ventas Regionales"])
    telefono: str = Field(description="Teléfono de referencia.", examples=["800-555-0192"])
    notas: str = Field(description="Notas operativas.", examples=["Crédito a 15 días."])


# --- Productos ---


class ProductoCrear(BaseModel):
    """Datos para dar de alta un producto. El stock inicia siempre en 0."""

    model_config = ConfigDict(extra="forbid")

    sku: str = Field(
        min_length=2,
        max_length=40,
        pattern=r"^[A-Za-z0-9._-]+$",
        description="Código SKU único del producto.",
        examples=["HER-MAR-016"],
    )
    nombre: str = Field(
        min_length=2,
        max_length=140,
        description="Nombre descriptivo del artículo.",
        examples=["Martillo de uña curva 16 oz mango fibra"],
    )
    descripcion: str = Field(
        default="",
        max_length=500,
        description="Especificaciones técnicas o presentación.",
        examples=["Cabeza de acero forjado con mango ergonómico antiderrapante."],
    )
    categoria_id: int = Field(
        gt=0,
        le=MAX_ID_ENTERO,
        description="Identificador de la categoría existente.",
        examples=[1],
    )
    proveedor_id: int | None = Field(
        default=None,
        gt=0,
        le=MAX_ID_ENTERO,
        description="Identificador opcional del proveedor principal.",
        examples=[1],
    )
    precio_centavos: int = Field(
        ge=0,
        le=MAX_PRECIO_CENTAVOS,
        description="Precio unitario en centavos enteros (ej. 18550 = $185.50).",
        examples=[18550],
    )
    stock_minimo: int = Field(
        default=0,
        ge=0,
        le=MAX_CANTIDAD,
        description="Umbral mínimo de existencias para alertas de reposición.",
        examples=[8],
    )

    _limpiar_textos = field_validator("sku", "nombre", "descripcion", mode="before")(
        _quitar_espacios
    )


class ProductoActualizar(BaseModel):
    """Datos editables de un producto. El stock solo cambia mediante movimientos."""

    model_config = ConfigDict(extra="forbid")

    sku: str | None = Field(
        default=None,
        min_length=2,
        max_length=40,
        pattern=r"^[A-Za-z0-9._-]+$",
        description="Nuevo código SKU único.",
        examples=["HER-MAR-016"],
    )
    nombre: str | None = Field(
        default=None,
        min_length=2,
        max_length=140,
        description="Nuevo nombre del artículo.",
        examples=["Martillo de uña curva 16 oz reforzado"],
    )
    descripcion: str | None = Field(
        default=None,
        max_length=500,
        description="Nueva descripción.",
    )
    categoria_id: int | None = Field(
        default=None,
        gt=0,
        le=MAX_ID_ENTERO,
        description="Nueva categoría.",
        examples=[1],
    )
    proveedor_id: int | None = Field(
        default=None,
        gt=0,
        le=MAX_ID_ENTERO,
        description="Nuevo proveedor principal.",
        examples=[2],
    )
    precio_centavos: int | None = Field(
        default=None,
        ge=0,
        le=MAX_PRECIO_CENTAVOS,
        description="Nuevo precio unitario en centavos enteros.",
        examples=[19900],
    )
    stock_minimo: int | None = Field(
        default=None,
        ge=0,
        le=MAX_CANTIDAD,
        description="Nuevo stock mínimo.",
        examples=[10],
    )
    activo: bool | None = Field(
        default=None,
        description="Activa o desactiva el producto en el catálogo.",
        examples=[True],
    )

    _limpiar_textos = field_validator("sku", "nombre", "descripcion", mode="before")(
        _quitar_espacios
    )


class ProductoSalida(BaseModel):
    """Producto del catálogo con información de categoría y existencias."""

    id: int = Field(description="Identificador único del producto.", examples=[1])
    sku: str = Field(description="Código SKU.", examples=["HER-MAR-016"])
    nombre: str = Field(
        description="Nombre del producto.",
        examples=["Martillo de uña curva 16 oz mango fibra"],
    )
    descripcion: str = Field(description="Descripción técnica.")
    categoria_id: int = Field(description="ID de la categoría.", examples=[1])
    categoria_nombre: str = Field(
        description="Nombre de la categoría.", examples=["Herramientas manuales"]
    )
    proveedor_id: int | None = Field(description="ID del proveedor.", examples=[1])
    proveedor_nombre: str | None = Field(
        description="Nombre del proveedor.",
        examples=["Distribuidora Ferretera del Sureste"],
    )
    precio_centavos: int = Field(
        description="Precio unitario en centavos enteros.", examples=[18550]
    )
    stock: int = Field(description="Existencia actual en unidades.", examples=[14])
    stock_minimo: int = Field(description="Mínimo deseado en unidades.", examples=[8])
    activo: bool = Field(description="Indica si el producto está activo.", examples=[True])
    creado_en: str = Field(
        description="Fecha de alta en UTC.", examples=["2026-03-01T12:00:00Z"]
    )
    actualizado_en: str = Field(
        description="Última actualización en UTC.", examples=["2026-03-10T18:15:00Z"]
    )


class ListaProductos(BaseModel):
    """Respuesta paginada de productos."""

    elementos: list[ProductoSalida]
    total: int = Field(description="Total de productos que coinciden con los filtros.", examples=[40])
    limite: int = Field(description="Cantidad máxima devuelta por página.", examples=[20])
    desplazamiento: int = Field(description="Cantidad de registros omitidos.", examples=[0])


class RespuestaBorradoProducto(BaseModel):
    """Respuesta cuando un producto con historial se desactiva en lugar de eliminarse."""

    desactivado: bool = Field(
        description="True cuando el producto se desactivó para preservar su historial.",
        examples=[True],
    )
    mensaje: str = Field(
        description="Explicación de la acción aplicada.",
        examples=[
            "El producto tiene movimientos registrados y fue desactivado para conservar el historial."
        ],
    )
    producto: ProductoSalida


# --- Movimientos ---


class MovimientoCrear(BaseModel):
    """Solicitud para registrar un movimiento que modifica el stock atómicamente."""

    producto_id: int = Field(
        gt=0, le=MAX_ID_ENTERO, description="ID del producto afectado.", examples=[1]
    )
    tipo: TipoMovimiento = Field(
        description=(
            "Tipo de movimiento: 'entrada' suma cantidad (>0), 'salida' resta cantidad (>0) "
            "y 'ajuste' aplica una diferencia positiva o negativa (!=0)."
        ),
        examples=["entrada"],
    )
    cantidad: int = Field(
        ge=-MAX_CANTIDAD,
        le=MAX_CANTIDAD,
        description="Unidades del movimiento. Para entrada/salida debe ser > 0; para ajuste != 0.",
        examples=[15],
    )
    motivo: str = Field(
        min_length=3,
        max_length=250,
        description="Motivo o referencia operativa (factura, venta, conteo físico).",
        examples=["Compra a proveedor - factura F-2026-084"],
    )

    @field_validator("motivo")
    @classmethod
    def limpiar_motivo(cls, valor: str) -> str:
        limpio = valor.strip()
        if len(limpio) < 3:
            raise ValueError("El motivo debe tener al menos 3 caracteres.")
        return limpio


class MovimientoSalida(BaseModel):
    """Movimiento de inventario registrado en el historial."""

    id: int = Field(description="ID del movimiento.", examples=[101])
    producto_id: int = Field(description="ID del producto.", examples=[1])
    producto_sku: str = Field(description="SKU del producto.", examples=["HER-MAR-016"])
    producto_nombre: str = Field(
        description="Nombre del producto.",
        examples=["Martillo de uña curva 16 oz mango fibra"],
    )
    usuario_id: int = Field(description="ID del usuario que registró el movimiento.", examples=[2])
    usuario_nombre: str = Field(description="Nombre de usuario.", examples=["encargado"])
    tipo: TipoMovimiento = Field(description="Tipo de movimiento.", examples=["entrada"])
    cantidad: int = Field(description="Cantidad aplicada.", examples=[15])
    stock_anterior: int = Field(description="Existencia antes del movimiento.", examples=[5])
    stock_posterior: int = Field(description="Existencia después del movimiento.", examples=[20])
    motivo: str = Field(description="Motivo del movimiento.")
    fecha_utc: str = Field(
        description="Fecha y hora UTC (ISO-8601).", examples=["2026-03-10T15:30:00Z"]
    )


class ListaMovimientos(BaseModel):
    """Respuesta paginada de movimientos de inventario."""

    elementos: list[MovimientoSalida]
    total: int = Field(description="Total de movimientos que coinciden.", examples=[85])
    limite: int = Field(description="Cantidad máxima devuelta.", examples=[50])
    desplazamiento: int = Field(description="Cantidad omitida.", examples=[0])


# --- Reportes ---


class ValorPorCategoria(BaseModel):
    """Resumen de valuación de inventario por categoría."""

    categoria_id: int = Field(examples=[1])
    categoria_nombre: str = Field(examples=["Herramientas manuales"])
    total_productos: int = Field(description="Cantidad de productos activos.", examples=[8])
    total_unidades: int = Field(description="Suma de existencias.", examples=[95])
    valor_centavos: int = Field(
        description="Valor total en centavos enteros (stock * precio_centavos).",
        examples=[1540200],
    )


class ReporteValorInventario(BaseModel):
    """Valuación total del inventario activo y desglose por categoría."""

    valor_total_centavos: int = Field(
        description="Valor total del inventario activo en centavos enteros.",
        examples=[12450800],
    )
    total_productos_activos: int = Field(examples=[40])
    total_unidades: int = Field(examples=[612])
    por_categoria: list[ValorPorCategoria]


class ProductoBajoMinimo(BaseModel):
    """Producto activo con existencias por debajo de su mínimo configurado."""

    id: int = Field(examples=[12])
    sku: str = Field(examples=["PLO-CIN-001"])
    nombre: str = Field(examples=["Cinta teflón 1/2 pulgada x 12 m"])
    categoria_nombre: str = Field(examples=["Plomería"])
    proveedor_nombre: str | None = Field(examples=["Distribuidora Ferretera del Sureste"])
    stock: int = Field(examples=[4])
    stock_minimo: int = Field(examples=[15])
    faltante: int = Field(
        description="Unidades necesarias para alcanzar el stock mínimo.", examples=[11]
    )
    precio_centavos: int = Field(examples=[1850])


class ReporteBajoMinimo(BaseModel):
    """Listado de productos activos cuyo stock es menor que stock_minimo."""

    total: int = Field(examples=[5])
    productos: list[ProductoBajoMinimo]
