# SPDX-FileCopyrightText: 2026 Genaro Aurelio Antonio Pacheco (Gaap72)
# SPDX-License-Identifier: MIT
# https://github.com/Gaap72/inventario-api · gaap72-fp-81cac52f5e
"""Exporta el esquema OpenAPI 3 de la API a docs/openapi.json."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from inventario.app import crear_app  # noqa: E402


def exportar_openapi(destino: Path | None = None) -> Path:
    ruta_salida = destino or (RAIZ / "docs" / "openapi.json")
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_dir:
        bd_temporal = Path(tmp_dir) / "openapi.db"
        app = crear_app(ruta_bd=bd_temporal, modo_demo=True)
        esquema = app.openapi()

    ruta_salida.write_text(
        json.dumps(esquema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return ruta_salida


def main() -> None:
    archivo = exportar_openapi()
    print(f"Esquema OpenAPI exportado en {archivo.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
