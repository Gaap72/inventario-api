# inventario-api

[![CI](https://github.com/Gaap72/inventario-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Gaap72/inventario-api/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab.svg)](pyproject.toml)

API REST para la gestión del inventario de una ferretería pequeña, construida con **Python 3.11+**, **FastAPI**, **`sqlite3` estándar (sin ORM)** y **PyJWT**.

Incluye base de datos relacional con claves foráneas y migraciones versionadas, autenticación JWT HS256, contraseñas con `hashlib.scrypt`, control de acceso por roles (`admin`, `encargado`, `lectura`), precios exactos en centavos enteros, movimientos atómicos de stock que impiden existencias negativas, reporte de valor del inventario y alerta de reposición, pruebas automatizadas con `pytest` y documentación OpenAPI 3.1 completa.

- **Demo estática (GitHub Pages):** <https://gaap72.github.io/inventario-api/>
- **Especificación OpenAPI:** [`docs/openapi.json`](docs/openapi.json) (27 operaciones REST en 14 rutas)

![Página del proyecto en GitHub Pages](capturas/inventario-pagina.png)

---

## Cómo arrancar

### 1. Modo demostración (local)

Crea e inicializa una base SQLite ficticia (**40 productos de ferretería, 7 categorías, 3 proveedores, 123 movimientos repartidos en varios días y 8 artículos bajo mínimo**), genera una clave JWT aleatoria nueva en cada arranque y levanta el servidor en `http://127.0.0.1:8000` (muestra un aviso si se expone fuera de `127.0.0.1`):

```bash
pip install -e .
python -m inventario --demo
```

La demo usa siempre `inventario_demo.db` e ignora `INVENTARIO_BD`; para elegir otro archivo, pasa `--bd`. Con `--reiniciar-demo` se regeneran los datos desde cero, y el comando se niega a hacerlo si la base contiene usuarios o datos que no son de la demo.

Swagger UI queda disponible en `http://127.0.0.1:8000/docs` y la comprobación de estado en `http://127.0.0.1:8000/salud`.

![Documentación interactiva OpenAPI generada por la API en /docs](capturas/inventario-swagger.png)

### 2. Modo producción (local) y primer administrador

Fuera de `--demo`, la base inicia vacía y la API **se niega a arrancar** si `INVENTARIO_CLAVE_JWT` no está definida o tiene menos de 16 caracteres.

Primero crea el usuario administrador con `python -m inventario crear-admin` (pide la contraseña de forma segura con `getpass`, o la lee de `INVENTARIO_ADMIN_CONTRASENA` si está definida):

```bash
export INVENTARIO_BD=inventario.db
python -m inventario crear-admin --usuario admin --nombre "Administración General"
```

Después define la clave JWT y arranca el servidor:

```bash
export INVENTARIO_CLAVE_JWT="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export INVENTARIO_ORIGENES_CORS="http://localhost:3000"

python -m inventario --host 0.0.0.0 --puerto 8000
```

También se puede ejecutar con `uvicorn`:

```bash
uvicorn inventario.app:crear_app_produccion --factory --host 0.0.0.0 --port 8000
```

> Si la base no tiene ningún usuario al arrancar y están definidas `INVENTARIO_ADMIN_USUARIO` e `INVENTARIO_ADMIN_CONTRASENA`, el administrador inicial también se crea automáticamente. Si ya existe al menos un usuario, esas variables se ignoran.

Consulta [`.env.example`](.env.example) para ver todas las variables soportadas.

### 3. Con Docker y Docker Compose

`docker-compose.yml` exige `INVENTARIO_CLAVE_JWT` (fallará si no está definida). Para dejar la API usable desde el primer arranque con un administrador inicial:

```bash
cp .env.example .env
# Edita .env y define:
#   INVENTARIO_CLAVE_JWT=<clave aleatoria de al menos 16 caracteres>
#   INVENTARIO_ADMIN_USUARIO=admin
#   INVENTARIO_ADMIN_CONTRASENA=<contraseña segura de al menos 8 caracteres>

docker compose up --build
```

Cuando la base `/datos/inventario.db` está vacía, el contenedor crea automáticamente ese usuario `admin` y ya puedes iniciar sesión en `POST http://127.0.0.1:8000/auth/token`. Después del primer arranque puedes retirar `INVENTARIO_ADMIN_CONTRASENA` de `.env` (el usuario queda guardado en el volumen `inventario_datos`).

Si prefieres crear administradores de forma interactiva dentro del contenedor en ejecución:

```bash
docker compose exec inventario-api python -m inventario crear-admin --usuario admin
```

El `Dockerfile` usa `python:3.12-slim`, ejecuta el proceso con un usuario sin privilegios (`appuser`), persiste la base SQLite en el volumen `/datos` e incluye un `HEALTHCHECK` sobre `GET /salud`.

---

## Usuarios de demostración (SOLO PARA DEMO)

> **Aviso:** Estas credenciales se crean únicamente al arrancar con `python -m inventario --demo`. Son **SOLO PARA DEMO** y nunca deben usarse en producción.

| Usuario | Contraseña (SOLO PARA DEMO) | Rol |
| --- | --- | --- |
| `admin` | `DemoAdmin2026!` | `admin` |
| `encargado` | `DemoEncargado2026!` | `encargado` |
| `lectura` | `DemoLectura2026!` | `lectura` |

---

## Ejemplos rápidos con `curl`

### 1. Iniciar sesión y obtener el token JWT

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=encargado&password=DemoEncargado2026!" \
  | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")
```

### 2. Listar productos con búsqueda, filtro y ordenación

```bash
curl -s "http://127.0.0.1:8000/productos?bajo_minimo=true&orden=-precio&limite=10" \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Registrar un movimiento de inventario (única vía para cambiar stock)

```bash
curl -s -X POST http://127.0.0.1:8000/movimientos \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"producto_id": 1, "tipo": "salida", "cantidad": 2, "motivo": "Venta mostrador #104"}'
```

### 4. Consultar reportes

```bash
curl -s http://127.0.0.1:8000/reportes/valor-inventario \
  -H "Authorization: Bearer $TOKEN"

curl -s http://127.0.0.1:8000/reportes/bajo-minimo \
  -H "Authorization: Bearer $TOKEN"
```

---

## Roles y permisos

| Recurso / Operación | `admin` | `encargado` | `lectura` |
| --- | :---: | :---: | :---: |
| `GET /salud`, `POST /auth/token` | Público | Público | Público |
| `GET /auth/yo`, `GET /productos`, `GET /categorias`, `GET /proveedores`, `GET /movimientos`, `GET /reportes/*` | Sí | Sí | Sí |
| `POST`/`PUT`/`PATCH`/`DELETE` en `/productos` y `/proveedores` | Sí | Sí | `403` |
| `POST /movimientos` | Sí | Sí | `403` |
| `POST`/`PUT`/`DELETE` en `/categorias` | Sí | `403` | `403` |
| `GET`/`POST`/`PATCH`/`DELETE` en `/usuarios` | Sí | `403` | `403` |

Todas las respuestas de error siguen el formato uniforme:

```json
{
  "error": {
    "codigo": "STOCK_INSUFICIENTE",
    "mensaje": "Stock insuficiente para 'Martillo 16 oz': disponible 4, se intentó descontar 5."
  }
}
```

---

## Decisiones de diseño

- **`sqlite3` estándar sin ORM:** consultas SQL explícitas y parametrizadas con `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL` y migraciones ligeras controladas por `PRAGMA user_version`. Evita capas mágicas y facilita auditar el comportamiento transaccional.
- **Precios en centavos enteros:** todos los precios (`precio_centavos`) y reportes (`valor_centavos`) usan enteros acotados para evitar imprecisiones de punto flotante (`18550` equivale a `$185.50`).
- **Stock modificable solo por movimientos:** el stock inicia en `0` al crear un producto, `PATCH /productos/{id}` rechaza cualquier intento de enviar `stock` (`extra="forbid"`), y `POST /movimientos` actualiza existencias e historial dentro de una transacción `BEGIN IMMEDIATE`, garantizando que dos salidas concurrentes nunca dejen existencias negativas (`409 Conflict`).
- **Borrado lógico para conservar auditoría:** eliminar un producto sin movimientos lo borra definitivamente (`204`); si ya tiene movimientos registrados, se desactiva (`activo=false`, `200`) para no romper ni perder el historial.
- **Autenticación con `hashlib.scrypt` y JWT HS256:** sal aleatoria de 16 bytes por usuario, verificación en tiempo constante con `hmac.compare_digest` (incluyendo un hash ficticio cuando el usuario no existe para igualar tiempos de respuesta) y tokens firmados con caducidad de 30 minutos (`sub`, `rol`, `iat`, `exp`).

---

## Seguridad y limitaciones honestas

- **SQLite para un solo nodo:** SQLite con WAL y `BEGIN IMMEDIATE` funciona muy bien para una tienda o una instancia única, pero no está diseñado para escalar horizontalmente con múltiples servidores escribiendo a la vez. Para despliegues distribuidos convendría migrar a PostgreSQL.
- **Límite de intentos en memoria y por usuario:** el bloqueo de 5 intentos fallidos en 15 minutos (`429`) vive en memoria del proceso (con limpieza de entradas expiradas y tope de memoria) y aplica por nombre de usuario. Esto tiene dos implicaciones: no se comparte entre múltiples workers ni sobrevive a reinicios, y un atacante que conozca un nombre de usuario (por ejemplo `admin`) puede provocar un bloqueo temporal de 15 minutos sobre esa cuenta. En producción conviene complementarlo con limitación por IP en el proxy inverso o WAF (o respaldarlo en Redis).
- **Sin revocación individual de JWT:** los tokens válidos caducan a los 30 minutos. No existe lista de revocación por token, aunque desactivar un usuario (`activo=false`) invalida inmediatamente sus solicitudes porque `obtener_usuario_actual` comprueba el estado y el rol de la cuenta en SQLite en cada petición.
- **HTTPS delegado:** el servidor `uvicorn` está pensado para ejecutarse detrás de un proxy inverso (Nginx, Caddy o Traefik) que termine TLS.

---

## Estructura del proyecto

```text
inventario-api/
├── inventario/
│   ├── __main__.py         # CLI: python -m inventario [--demo | crear-admin]
│   ├── app.py              # Fábrica crear_app(ruta_bd, clave_jwt), admin inicial y OpenAPI
│   ├── bd.py               # Conexión sqlite3, esquema y PRAGMA user_version
│   ├── config.py           # Variables de entorno y validación de clave JWT
│   ├── datos_demo.py       # Semilla ficticia de ferretería (40 productos)
│   ├── errores.py          # Manejadores globales y JSON uniforme de error
│   ├── modelos.py          # Esquemas Pydantic v2 con límites, descripciones y ejemplos
│   ├── seguridad.py        # scrypt, JWT HS256, RBAC y limitador de intentos acotado
│   └── rutas/              # auth, categorias, movimientos, productos, proveedores, reportes, salud, usuarios
├── scripts/
│   └── exportar_openapi.py # Genera docs/openapi.json
├── docs/                   # Sitio estático para GitHub Pages + openapi.json
├── tests/                  # Suite pytest sin red con BD temporal por prueba
├── Dockerfile
└── docker-compose.yml
```

---

## Pruebas y calidad

La suite cuenta con **33 pruebas automatizadas** con `fastapi.testclient.TestClient` y una base SQLite temporal por prueba (sin acceso a red), cubriendo autenticación, caducidad y manipulación de tokens, verificación de tiempos en usuarios inexistentes, límite de intentos `429` y limpieza de memoria, creación del primer administrador (CLI y variables de entorno), matriz de roles, CRUD, validaciones numéricas y de SKU duplicado, escape de comodines en búsqueda, concurrencia de salidas con `ThreadPoolExecutor`, paginación/filtros, borrado lógico, reportes exactos, consistencia de datos demo y protección de bases ajenas a la demo.

```bash
pip install -e ".[dev]"
python -B -m pytest -q -p no:cacheprovider
python -m ruff check .
python scripts/exportar_openapi.py
```

---

## Licencia

Distribuido bajo licencia **MIT**. Consulta [`LICENSE`](LICENSE).

## Uso y atribución

Puedes usar este código bajo la licencia MIT, también en proyectos comerciales. La condición es conservar el aviso de copyright y el texto de la licencia. Si te sirve, se agradece una mención con enlace a [este repositorio](https://github.com/Gaap72/inventario-api).

Los archivos llevan un encabezado de autoría y un identificador de origen (`gaap72-fp-81cac52f5e`) que solo sirve para reconocer copias: es texto fijo y no recopila ni envía datos. Más en [NOTICE](NOTICE) y [CITATION.cff](CITATION.cff).

---

## English

### Overview

**inventario-api** is a production-style REST API for managing a small hardware store's inventory, built with **Python 3.11+**, **FastAPI**, Python's standard **`sqlite3` library (no ORM)**, and **PyJWT**.

It showcases practical backend engineering fundamentals: relational schema integrity with foreign keys and versioned migrations (`PRAGMA user_version`), `hashlib.scrypt` password hashing with random salts and constant-time verification, HS256 JWT authentication (30-minute expiration), role-based access control (`admin`, `encargado`, `lectura`), exact integer-cent pricing, atomic movement-based stock control, inventory valuation and low-stock alert reports, uniform JSON errors, automated `pytest` coverage, and a full OpenAPI 3.1 specification.

- **Static GitHub Pages site:** <https://gaap72.github.io/inventario-api/>
- **OpenAPI 3.1 spec:** [`docs/openapi.json`](docs/openapi.json) (27 REST operations across 14 paths)

### Quick Start

#### 1. Demo mode (local)

Seeds a fictional hardware store database (**40 products, 7 categories, 3 suppliers, 123 multi-day movements, 8 low-stock items**), generates a fresh random JWT secret on every startup, and runs `uvicorn` on `http://127.0.0.1:8000` (printing a warning if bound outside `127.0.0.1`):

```bash
pip install -e .
python -m inventario --demo
```

The demo always uses `inventario_demo.db` and ignores `INVENTARIO_BD`; pass `--bd` to choose another file. `--reiniciar-demo` regenerates the data from scratch and refuses to run if the database contains users or data that don't belong to the demo.

Interactive Swagger UI is available at `http://127.0.0.1:8000/docs`, and the health endpoint at `http://127.0.0.1:8000/salud`.

#### 2. Production mode (local) & first admin user

Outside `--demo`, the database starts empty and the application refuses to start unless `INVENTARIO_CLAVE_JWT` is set with at least 16 characters.

Create the initial admin account with `python -m inventario crear-admin` (prompts securely via `getpass`, or reads `INVENTARIO_ADMIN_CONTRASENA` if set):

```bash
export INVENTARIO_BD=inventario.db
python -m inventario crear-admin --usuario admin --nombre "Administración General"
```

Then set `INVENTARIO_CLAVE_JWT` and start the server:

```bash
export INVENTARIO_CLAVE_JWT="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export INVENTARIO_ORIGENES_CORS="http://localhost:3000"

python -m inventario --host 0.0.0.0 --puerto 8000
```

You can also run it directly with `uvicorn`:

```bash
uvicorn inventario.app:crear_app_produccion --factory --host 0.0.0.0 --port 8000
```

> If the database has no users on startup and both `INVENTARIO_ADMIN_USUARIO` and `INVENTARIO_ADMIN_CONTRASENA` are set, the initial admin is created automatically. Once at least one user exists, those variables are ignored.

#### 3. Docker & Docker Compose

`docker-compose.yml` requires `INVENTARIO_CLAVE_JWT` (it fails fast if unset). To make the API immediately usable on first boot:

```bash
cp .env.example .env
# Edit .env and set:
#   INVENTARIO_CLAVE_JWT=<random secret of at least 16 characters>
#   INVENTARIO_ADMIN_USUARIO=admin
#   INVENTARIO_ADMIN_CONTRASENA=<strong password of at least 8 characters>

docker compose up --build
```

When `/datos/inventario.db` has no users yet, the container creates that `admin` account on startup so you can immediately authenticate against `POST http://127.0.0.1:8000/auth/token`. After the first startup, you can remove `INVENTARIO_ADMIN_CONTRASENA` from `.env` (the user remains stored in the `inventario_datos` volume).

Alternatively, create an admin interactively inside the running container:

```bash
docker compose exec inventario-api python -m inventario crear-admin --usuario admin
```

The `Dockerfile` uses `python:3.12-slim`, runs as a non-root user (`appuser`), mounts `/datos` for SQLite persistence, and includes a `HEALTHCHECK` against `GET /salud`.

### Demo Credentials (DEMO ONLY)

> **Warning:** Created only when running `python -m inventario --demo`. Strictly **DEMO ONLY**.

| Username | Password (DEMO ONLY) | Role |
| --- | --- | --- |
| `admin` | `DemoAdmin2026!` | `admin` |
| `encargado` | `DemoEncargado2026!` | `encargado` |
| `lectura` | `DemoLectura2026!` | `lectura` |

### Quick `curl` Examples

#### 1. Sign in and store the JWT token

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=encargado&password=DemoEncargado2026!" \
  | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")
```

#### 2. List products with search, filters, and sorting

```bash
curl -s "http://127.0.0.1:8000/productos?bajo_minimo=true&orden=-precio&limite=10" \
  -H "Authorization: Bearer $TOKEN"
```

#### 3. Record an inventory movement (the only way to change stock)

```bash
curl -s -X POST http://127.0.0.1:8000/movimientos \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"producto_id": 1, "tipo": "salida", "cantidad": 2, "motivo": "Venta mostrador #104"}'
```

#### 4. Fetch valuation and low-stock reports

```bash
curl -s http://127.0.0.1:8000/reportes/valor-inventario \
  -H "Authorization: Bearer $TOKEN"

curl -s http://127.0.0.1:8000/reportes/bajo-minimo \
  -H "Authorization: Bearer $TOKEN"
```

### Roles & Permissions

| Resource / Operation | `admin` | `encargado` | `lectura` |
| --- | :---: | :---: | :---: |
| `GET /salud`, `POST /auth/token` | Public | Public | Public |
| `GET /auth/yo`, `GET /productos`, `GET /categorias`, `GET /proveedores`, `GET /movimientos`, `GET /reportes/*` | Yes | Yes | Yes |
| `POST`/`PUT`/`PATCH`/`DELETE` on `/productos` and `/proveedores` | Yes | Yes | `403` |
| `POST /movimientos` | Yes | Yes | `403` |
| `POST`/`PUT`/`DELETE` on `/categorias` | Yes | `403` | `403` |
| `GET`/`POST`/`PATCH`/`DELETE` on `/usuarios` | Yes | `403` | `403` |

All error responses share a uniform JSON envelope:

```json
{
  "error": {
    "codigo": "STOCK_INSUFICIENTE",
    "mensaje": "Stock insuficiente para 'Martillo 16 oz': disponible 4, se intentó descontar 5."
  }
}
```

### Project Structure

```text
inventario-api/
├── inventario/
│   ├── __main__.py         # CLI: python -m inventario [--demo | crear-admin]
│   ├── app.py              # crear_app(ruta_bd, clave_jwt) factory, initial admin & OpenAPI
│   ├── bd.py               # sqlite3 connection, schema, and PRAGMA user_version migrations
│   ├── config.py           # Environment variables and JWT secret validation
│   ├── datos_demo.py       # Fictional hardware store seed data (40 products)
│   ├── errores.py          # Global exception handlers and uniform JSON error envelope
│   ├── modelos.py          # Pydantic v2 schemas with numeric bounds, docs, and examples
│   ├── seguridad.py        # scrypt, HS256 JWT, RBAC, and bounded login rate limiter
│   └── rutas/              # auth, categorias, movimientos, productos, proveedores, reportes, salud, usuarios
├── scripts/
│   └── exportar_openapi.py # Exports docs/openapi.json
├── docs/                   # Static GitHub Pages site + openapi.json
├── tests/                  # Offline pytest suite with temporary SQLite DB per test
├── Dockerfile
└── docker-compose.yml
```

### Key Design Decisions

- **Standard `sqlite3` without an ORM:** Explicit parameterized SQL queries, `PRAGMA foreign_keys=ON`, WAL mode, and schema migrations via `PRAGMA user_version`.
- **Integer-cent pricing:** All unit prices and valuation totals are stored and summed as bounded integers (e.g., `18550` = `$185.50`) to eliminate floating-point rounding drift.
- **Movements-only stock mutations:** Products always start at `0` stock and direct stock edits are rejected (`422`). Every stock change goes through `POST /movimientos` inside a `BEGIN IMMEDIATE` transaction so concurrent withdrawals cannot drive stock below zero (`409 Conflict`).
- **Soft delete for audited products:** Deleting a product without movements permanently removes it (`204`); deleting a product with movement history deactivates it (`activo=false`, `200`) to keep the audit trail intact.
- **Constant-time password verification:** Uses `hashlib.scrypt` with random 16-byte salts, `hmac.compare_digest`, and a dummy scrypt hash for unknown usernames to equalize response times.

### Security & Honest Limitations

- **Single-node SQLite:** Suitable for a single-server deployment; horizontal multi-instance scaling would require migrating to PostgreSQL.
- **In-memory per-username login rate limiter:** Limiting to 5 failed attempts per 15 minutes (`429`) lives in process memory (with expired-entry cleanup and a memory cap) and keys by username. It is not shared across multiple workers or restarts, and an attacker who knows a username (such as `admin`) can temporarily lock out that account for 15 minutes. In production, pair it with IP-based rate limiting at your reverse proxy/WAF or back it with Redis.
- **No per-token revocation list:** JWTs expire after 30 minutes; deactivating a user account immediately blocks subsequent requests because each request verifies active user status and role in SQLite.
- **TLS termination:** Expected to run behind a reverse proxy (Nginx, Caddy, or Traefik) in production.

### Testing & Linting

33 offline `pytest` tests run against an isolated temporary SQLite database per test:

```bash
pip install -e ".[dev]"
python -B -m pytest -q -p no:cacheprovider
python -m ruff check .
python scripts/exportar_openapi.py
```

### License

MIT License — see [`LICENSE`](LICENSE).

### Use and attribution

You may use this code under the MIT License, including in commercial projects, as long as you keep the copyright notice and the license text. If you find it useful, a mention linking to [this repository](https://github.com/Gaap72/inventario-api) is appreciated.

Files carry an authorship header and an origin identifier (`gaap72-fp-81cac52f5e`) whose only purpose is to recognize copies: it is fixed text and neither collects nor sends data. See [NOTICE](NOTICE) and [CITATION.cff](CITATION.cff).
