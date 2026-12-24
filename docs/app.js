// SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
// SPDX-License-Identifier: MIT
// https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e

(() => {
  "use strict";

  const TRADUCCIONES = {
    es: {
      skip: "Saltar al contenido principal",
      nav_arch: "Arquitectura",
      nav_er: "Modelo ER",
      nav_roles: "Roles",
      nav_endpoints: "Endpoints",
      nav_examples: "Ejemplos curl",
      hero_badge: "FastAPI · sqlite3 sin ORM · PyJWT · Python 3.11+",
      hero_title: "API REST profesional para inventario de ferretería",
      hero_desc:
        "Backend completo con base de datos relacional SQLite, autenticación JWT HS256, contraseñas con scrypt, control de roles, precios exactos en centavos enteros y movimientos de stock atómicos que impiden existencias negativas.",
      hero_cta_endpoints: "Explorar endpoints",
      hero_cta_repo: "Ver repositorio en GitHub",
      metric_endpoints: "Operaciones REST",
      metric_tables: "Tablas SQLite + FK",
      metric_roles: "Roles RBAC",
      metric_deps: "Dependencias ORM",
      arch_title: "Decisiones de ingeniería",
      arch_sub:
        "Diseñada como backend mantenible y verificable, priorizando integridad de datos y simplicidad operativa.",
      card_sqlite_title: "sqlite3 estándar sin ORM",
      card_sqlite_body:
        "Consultas SQL explícitas y parametrizadas, claves foráneas activas (PRAGMA foreign_keys=ON), modo WAL y migraciones versionadas mediante PRAGMA user_version.",
      card_stock_title: "Stock solo por movimientos",
      card_stock_body:
        "Las existencias inician en 0 y únicamente cambian con POST /movimientos dentro de una transacción BEGIN IMMEDIATE. Cualquier salida que deje stock negativo responde 409.",
      card_cents_title: "Precios en centavos enteros",
      card_cents_body:
        "Todos los importes y reportes se almacenan y calculan como enteros (ej. 18550 = $185.50), eliminando errores de redondeo de punto flotante.",
      card_sec_title: "Seguridad y errores uniformes",
      card_sec_body:
        'Contraseñas con hashlib.scrypt y sal aleatoria comparadas en tiempo constante, JWT HS256 de 30 min, límite de intentos fallidos (429) y formato uniforme {"error": {"codigo", "mensaje"}}.',
      er_title: "Modelo de datos (Entidad-Relación)",
      er_sub:
        "Claves foráneas restringidas (ON DELETE RESTRICT) y borrado lógico automático en productos con historial.",
      roles_title: "Control de acceso por roles (RBAC)",
      roles_sub:
        "Todas las rutas protegidas validan el token JWT (401 si falta, caducó o fue manipulado) y verifican el rol (403 si es insuficiente).",
      col_resource: "Recurso / Operación",
      row_health: "Salud y login (`/salud`, `/auth/token`)",
      row_get: "Consultas GET (productos, categorías, proveedores, movimientos, reportes)",
      row_write: "Alta, edición y borrado de productos y proveedores",
      row_mov: "Registro de movimientos (`POST /movimientos`)",
      row_cat_write: "Alta, edición y borrado de categorías (`/categorias`)",
      row_users: "Gestión de usuarios (`/usuarios`)",
      perm_public: "Público",
      perm_yes: "Permitido",
      demo_creds_title: "Usuarios de demostración (SOLO PARA DEMO con `python -m inventario --demo`):",
      ep_title: "Catálogo interactivo de endpoints",
      ep_sub:
        "Generado dinámicamente desde `docs/openapi.json` con JavaScript puro (sin librerías ni CDN). Haz clic en cualquier fila para inspeccionar parámetros y respuestas.",
      ep_search_label: "Filtrar endpoints",
      ep_search_ph: "Buscar por ruta, método o descripción...",
      ep_method_label: "Método HTTP",
      ep_all_methods: "Todos los métodos",
      ep_col_method: "Método",
      ep_col_path: "Ruta",
      ep_col_tag: "Recurso",
      ep_col_summary: "Descripción",
      ep_col_auth: "Acceso",
      ex_title: "Ejemplos rápidos con curl",
      ex_sub:
        "Arranca la demo local con `python -m inventario --demo` y prueba el flujo completo desde tu terminal.",
      ex_1_title: "1. Obtener token JWT",
      ex_2_title: "2. Listar productos bajo mínimo",
      ex_3_title: "3. Registrar movimiento atómico",
      ex_4_title: "4. Reporte de valor del inventario",
      copy: "Copiar",
      copied: "Copiado",
      footer_note: "Página estática sin dependencias externas, generada a partir del esquema OpenAPI 3.",
      tag_all: "Todos",
      auth_jwt: "JWT Bearer",
      auth_public: "Público",
      status_count: "Mostrando {shown} de {total} operaciones (OpenAPI {ver}).",
      status_empty: "No hay operaciones que coincidan con el filtro actual.",
      status_error:
        "No se pudo cargar openapi.json. Si abriste este archivo con file://, sírvelo con: python -m http.server -d docs 8080",
      detail_params: "Parámetros",
      detail_body: "Cuerpo de solicitud",
      detail_responses: "Respuestas",
      detail_none: "Sin parámetros adicionales.",
    },
    en: {
      skip: "Skip to main content",
      nav_arch: "Architecture",
      nav_er: "ER Model",
      nav_roles: "Roles",
      nav_endpoints: "Endpoints",
      nav_examples: "curl Examples",
      hero_badge: "FastAPI · sqlite3 without ORM · PyJWT · Python 3.11+",
      hero_title: "Production-style REST API for hardware store inventory",
      hero_desc:
        "Complete backend powered by relational SQLite, HS256 JWT authentication, scrypt password hashing, role-based access control, exact integer-cent pricing, and atomic stock movements that prevent negative stock.",
      hero_cta_endpoints: "Explore endpoints",
      hero_cta_repo: "View on GitHub",
      metric_endpoints: "REST Operations",
      metric_tables: "SQLite Tables + FK",
      metric_roles: "RBAC Roles",
      metric_deps: "ORM Dependencies",
      arch_title: "Engineering decisions",
      arch_sub:
        "Built as a maintainable, testable backend focused on data integrity and operational clarity.",
      card_sqlite_title: "Standard sqlite3 without ORM",
      card_sqlite_body:
        "Explicit parameterized SQL queries, enforced foreign keys (PRAGMA foreign_keys=ON), WAL mode, and versioned migrations via PRAGMA user_version.",
      card_stock_title: "Movements-only stock updates",
      card_stock_body:
        "Products start at 0 stock and change exclusively through POST /movimientos inside a BEGIN IMMEDIATE transaction. Any attempt to go negative returns 409.",
      card_cents_title: "Integer-cent pricing",
      card_cents_body:
        "All prices and valuation reports are stored and aggregated as integer cents (e.g. 18550 = $185.50), preventing floating-point rounding bugs.",
      card_sec_title: "Security & uniform errors",
      card_sec_body:
        'Salted hashlib.scrypt password hashes with constant-time checks, 30-min HS256 JWTs, login rate limiting (429), and uniform {"error": {"codigo", "mensaje"}} responses.',
      er_title: "Data Model (Entity-Relationship)",
      er_sub:
        "Restricted foreign keys (ON DELETE RESTRICT) and automatic soft-deletion for products with movement history.",
      roles_title: "Role-Based Access Control (RBAC)",
      roles_sub:
        "Protected routes validate the JWT token (401 when missing, expired, or tampered) and enforce role permissions (403 when insufficient).",
      col_resource: "Resource / Operation",
      row_health: "Health & login (`/salud`, `/auth/token`)",
      row_get: "Read GET endpoints (products, categories, suppliers, movements, reports)",
      row_write: "Create, update, delete products and suppliers",
      row_mov: "Record inventory movements (`POST /movimientos`)",
      row_cat_write: "Create, update, delete categories (`/categorias`)",
      row_users: "User management (`/usuarios`)",
      perm_public: "Public",
      perm_yes: "Allowed",
      demo_creds_title: "Demo users (DEMO ONLY with `python -m inventario --demo`):",
      ep_title: "Interactive endpoint reference",
      ep_sub:
        "Dynamically generated from `docs/openapi.json` using vanilla JavaScript (no external libraries or CDN). Click any row to inspect parameters and responses.",
      ep_search_label: "Filter endpoints",
      ep_search_ph: "Search by path, method, or description...",
      ep_method_label: "HTTP Method",
      ep_all_methods: "All methods",
      ep_col_method: "Method",
      ep_col_path: "Path",
      ep_col_tag: "Resource",
      ep_col_summary: "Summary",
      ep_col_auth: "Access",
      ex_title: "Quick curl examples",
      ex_sub:
        "Start the local demo with `python -m inventario --demo` and test the full workflow from your terminal.",
      ex_1_title: "1. Obtain JWT token",
      ex_2_title: "2. List low-stock products",
      ex_3_title: "3. Record atomic movement",
      ex_4_title: "4. Inventory valuation report",
      copy: "Copy",
      copied: "Copied",
      footer_note: "Zero-dependency static page generated from the OpenAPI 3 specification.",
      tag_all: "All",
      auth_jwt: "JWT Bearer",
      auth_public: "Public",
      status_count: "Showing {shown} of {total} operations (OpenAPI {ver}).",
      status_empty: "No operations match the current filter.",
      status_error:
        "Could not load openapi.json. If opened via file://, serve it locally with: python -m http.server -d docs 8080",
      detail_params: "Parameters",
      detail_body: "Request body",
      detail_responses: "Responses",
      detail_none: "No additional parameters.",
    },
  };

  const ORDEN_METODOS = ["GET", "POST", "PUT", "PATCH", "DELETE"];
  const estado = {
    idioma: localStorage.getItem("inventario_idioma") || "es",
    tema:
      localStorage.getItem("inventario_tema") ||
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro"),
    etiquetaActiva: "",
    metodoActivo: "",
    textoBusqueda: "",
    esquema: null,
    operaciones: [],
    filaAbierta: null,
  };

  const t = (clave) => TRADUCCIONES[estado.idioma][clave] || clave;

  function aplicarTema(tema) {
    estado.tema = tema;
    document.documentElement.setAttribute("data-tema", tema);
    localStorage.setItem("inventario_tema", tema);
    const btn = document.getElementById("btn-tema");
    btn.textContent = tema === "oscuro" ? "☀" : "☾";
    btn.setAttribute("aria-pressed", String(tema === "oscuro"));
  }

  function renderizarTextoConCodigo(el, texto) {
    el.textContent = "";
    const partes = texto.split(/`([^`]+)`/);
    partes.forEach((parte, indice) => {
      if (!parte) return;
      if (indice % 2 === 1) {
        const code = document.createElement("code");
        code.textContent = parte;
        el.appendChild(code);
      } else {
        el.appendChild(document.createTextNode(parte));
      }
    });
  }

  function aplicarIdioma(idioma) {
    estado.idioma = idioma;
    document.documentElement.lang = idioma;
    localStorage.setItem("inventario_idioma", idioma);
    document.getElementById("btn-idioma").textContent = idioma === "es" ? "EN" : "ES";

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const texto = t(el.dataset.i18n);
      if (texto.includes("`")) {
        renderizarTextoConCodigo(el, texto);
      } else {
        el.textContent = texto;
      }
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.placeholder = t(el.dataset.i18nPlaceholder);
    });

    if (estado.esquema) {
      renderizarEtiquetas();
      renderizarTabla();
    }
  }

  function resolverRef(ref) {
    if (!ref || !ref.startsWith("#/") || !estado.esquema) return null;
    return ref
      .slice(2)
      .split("/")
      .reduce((acc, parte) => (acc ? acc[parte] : null), estado.esquema);
  }

  function describirEsquema(esquema) {
    if (!esquema) return "";
    if (esquema.$ref) {
      const nombre = esquema.$ref.split("/").pop();
      const resuelto = resolverRef(esquema.$ref);
      const props = resuelto && resuelto.properties ? Object.keys(resuelto.properties) : [];
      return props.length ? `${nombre} { ${props.join(", ")} }` : nombre;
    }
    if (esquema.type === "array" && esquema.items) {
      return `array<${describirEsquema(esquema.items)}>`;
    }
    if (Array.isArray(esquema.anyOf)) {
      return esquema.anyOf.map(describirEsquema).filter(Boolean).join(" | ");
    }
    return esquema.type || "object";
  }

  function extraerOperaciones(esquema) {
    const lista = [];
    const rutas = esquema.paths || {};
    Object.entries(rutas).forEach(([ruta, metodos]) => {
      ORDEN_METODOS.forEach((metodo) => {
        const op = metodos[metodo.toLowerCase()];
        if (!op) return;
        const etiqueta = (op.tags && op.tags[0]) || "General";
        const requiereAuth = Array.isArray(op.security) && op.security.length > 0;
        lista.push({
          id: `${metodo}:${ruta}`,
          metodo,
          ruta,
          etiqueta,
          resumen: op.summary || "",
          descripcion: op.description || "",
          requiereAuth,
          parametros: op.parameters || [],
          cuerpo: op.requestBody || null,
          respuestas: op.responses || {},
        });
      });
    });
    return lista;
  }

  function renderizarEtiquetas() {
    const contenedor = document.getElementById("filtros-etiquetas");
    contenedor.innerHTML = "";
    const etiquetas = [...new Set(estado.operaciones.map((op) => op.etiqueta))];

    const crearPildora = (valor, texto) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pildora" + (estado.etiquetaActiva === valor ? " activa" : "");
      btn.textContent = texto;
      btn.addEventListener("click", () => {
        estado.etiquetaActiva = valor;
        estado.filaAbierta = null;
        renderizarEtiquetas();
        renderizarTabla();
      });
      return btn;
    };

    contenedor.appendChild(crearPildora("", t("tag_all")));
    etiquetas.forEach((et) => contenedor.appendChild(crearPildora(et, et)));
  }

  function construirDetalle(op) {
    const tr = document.createElement("tr");
    tr.className = "fila-detalle";
    const td = document.createElement("td");
    td.colSpan = 5;

    if (op.descripcion) {
      const p = document.createElement("p");
      p.textContent = op.descripcion;
      p.style.marginTop = "0";
      td.appendChild(p);
    }

    const grid = document.createElement("div");
    grid.className = "detalle-grid";

    // Parámetros
    const bParams = document.createElement("div");
    bParams.className = "detalle-bloque";
    const hParams = document.createElement("h4");
    hParams.textContent = t("detail_params");
    bParams.appendChild(hParams);
    if (op.parametros.length) {
      const ul = document.createElement("ul");
      op.parametros.forEach((param) => {
        const li = document.createElement("li");
        const code = document.createElement("code");
        code.textContent = `${param.name}${param.required ? " *" : ""}`;
        const tipo = describirEsquema(param.schema);
        li.appendChild(code);
        li.appendChild(
          document.createTextNode(
            ` (${param.in}, ${tipo})${param.description ? ` — ${param.description}` : ""}`
          )
        );
        ul.appendChild(li);
      });
      bParams.appendChild(ul);
    } else {
      const vacio = document.createElement("p");
      vacio.textContent = t("detail_none");
      vacio.style.margin = "0";
      bParams.appendChild(vacio);
    }
    grid.appendChild(bParams);

    // Cuerpo de solicitud
    if (op.cuerpo && op.cuerpo.content) {
      const bBody = document.createElement("div");
      bBody.className = "detalle-bloque";
      const hBody = document.createElement("h4");
      hBody.textContent = t("detail_body");
      bBody.appendChild(hBody);
      const ul = document.createElement("ul");
      Object.entries(op.cuerpo.content).forEach(([mime, info]) => {
        const li = document.createElement("li");
        const cMime = document.createElement("code");
        cMime.textContent = mime;
        const cDesc = document.createElement("code");
        cDesc.textContent = describirEsquema(info.schema);
        li.append(cMime, document.createTextNode(" → "), cDesc);
        ul.appendChild(li);
      });
      bBody.appendChild(ul);
      grid.appendChild(bBody);
    }

    // Respuestas
    const bResp = document.createElement("div");
    bResp.className = "detalle-bloque";
    const hResp = document.createElement("h4");
    hResp.textContent = t("detail_responses");
    bResp.appendChild(hResp);
    const ulResp = document.createElement("ul");
    Object.entries(op.respuestas).forEach(([codigo, info]) => {
      const li = document.createElement("li");
      const cCod = document.createElement("code");
      cCod.textContent = codigo;
      li.append(cCod, document.createTextNode(` — ${info.description || ""}`));
      ulResp.appendChild(li);
    });
    bResp.appendChild(ulResp);
    grid.appendChild(bResp);

    td.appendChild(grid);
    tr.appendChild(td);
    return tr;
  }

  function renderizarTabla(idFoco = null) {
    const tbody = document.getElementById("cuerpo-endpoints");
    const aviso = document.getElementById("estado-openapi");
    tbody.innerHTML = "";

    const consulta = estado.textoBusqueda.trim().toLowerCase();
    const filtradas = estado.operaciones.filter((op) => {
      if (estado.etiquetaActiva && op.etiqueta !== estado.etiquetaActiva) return false;
      if (estado.metodoActivo && op.metodo !== estado.metodoActivo) return false;
      if (consulta) {
        const texto = `${op.metodo} ${op.ruta} ${op.etiqueta} ${op.resumen} ${op.descripcion}`.toLowerCase();
        if (!texto.includes(consulta)) return false;
      }
      return true;
    });

    if (!filtradas.length) {
      aviso.textContent = t("status_empty");
      return;
    }

    aviso.textContent = t("status_count")
      .replace("{shown}", String(filtradas.length))
      .replace("{total}", String(estado.operaciones.length))
      .replace("{ver}", estado.esquema.openapi || "3.1");

    let filaParaFoco = null;

    filtradas.forEach((op) => {
      const tr = document.createElement("tr");
      tr.className = "fila-endpoint";
      tr.tabIndex = 0;
      tr.setAttribute("aria-expanded", String(estado.filaAbierta === op.id));

      const alternar = () => {
        estado.filaAbierta = estado.filaAbierta === op.id ? null : op.id;
        renderizarTabla(op.id);
      };
      tr.addEventListener("click", alternar);
      tr.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          alternar();
        }
      });

      const tdMetodo = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = `insignia-metodo metodo-${op.metodo}`;
      badge.textContent = op.metodo;
      tdMetodo.appendChild(badge);

      const tdRuta = document.createElement("td");
      const spanRuta = document.createElement("span");
      spanRuta.className = "ruta-codigo";
      spanRuta.textContent = op.ruta;
      tdRuta.appendChild(spanRuta);

      const tdTag = document.createElement("td");
      tdTag.textContent = op.etiqueta;

      const tdResumen = document.createElement("td");
      tdResumen.textContent = op.resumen;

      const tdAcceso = document.createElement("td");
      const acceso = document.createElement("span");
      acceso.className = "insignia-acceso";
      acceso.textContent = op.requiereAuth ? t("auth_jwt") : t("auth_public");
      tdAcceso.appendChild(acceso);

      tr.append(tdMetodo, tdRuta, tdTag, tdResumen, tdAcceso);
      tbody.appendChild(tr);

      if (idFoco === op.id) {
        filaParaFoco = tr;
      }

      if (estado.filaAbierta === op.id) {
        tbody.appendChild(construirDetalle(op));
      }
    });

    if (filaParaFoco) {
      filaParaFoco.focus({ preventScroll: true });
    }
  }

  async function cargarOpenAPI() {
    const aviso = document.getElementById("estado-openapi");
    try {
      const resp = await fetch("./openapi.json", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      estado.esquema = await resp.json();
      estado.operaciones = extraerOperaciones(estado.esquema);
      document.getElementById("metrica-endpoints").textContent = String(
        estado.operaciones.length
      );
      renderizarEtiquetas();
      renderizarTabla();
    } catch (_err) {
      aviso.textContent = t("status_error");
    }
  }

  function configurarEventos() {
    document.getElementById("btn-tema").addEventListener("click", () => {
      aplicarTema(estado.tema === "oscuro" ? "claro" : "oscuro");
    });

    document.getElementById("btn-idioma").addEventListener("click", () => {
      aplicarIdioma(estado.idioma === "es" ? "en" : "es");
    });

    document.getElementById("filtro-texto").addEventListener("input", (ev) => {
      estado.textoBusqueda = ev.target.value;
      renderizarTabla();
    });

    document.getElementById("filtro-metodo").addEventListener("change", (ev) => {
      estado.metodoActivo = ev.target.value;
      renderizarTabla();
    });

    document.querySelectorAll(".btn-copiar").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const objetivo = document.getElementById(btn.dataset.copiar);
        if (!objetivo) return;
        try {
          await navigator.clipboard.writeText(objetivo.textContent.trim());
          btn.textContent = t("copied");
          window.setTimeout(() => {
            btn.textContent = t("copy");
          }, 1500);
        } catch (_err) {
          // Si el portapapeles no está disponible, seleccionamos el texto
          const rango = document.createRange();
          rango.selectNodeContents(objetivo);
          const sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(rango);
        }
      });
    });
  }

  aplicarTema(estado.tema);
  aplicarIdioma(estado.idioma);
  configurarEventos();
  cargarOpenAPI();
})();

// Crédito de autoría en la consola.
console.info('inventario-api · © 2026 Gaap72 · https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e');
