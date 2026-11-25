"""Genera docs/data_dictionary.md a partir de los artefactos de dbt.

Las descripciones viven en los .yml de dbt y los tipos en el warehouse; escribirlos otra vez a mano
haría que el diccionario se desactualizara. Uso: make docs
"""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TARGET = RAIZ / "dbt_metrobus" / "target"
SALIDA = RAIZ / "docs" / "data_dictionary.md"

# Del consumo hacia el origen: quien consulta busca primero los marts.
CAPAS = {
    "marts": "Tablas para consultar.",
    "intermediate": "Vistas con las reglas de negocio.",
    "staging": "Vistas con limpieza y tipos, una por fuente.",
    "seeds": "Catálogos en CSV versionados en el repositorio.",
    "raw": "Datos tal como llegan del portal.",
}


def en_una_linea(texto: str) -> str:
    return " ".join(texto.split()).replace("|", r"\|")


def describir_tabla(nodo: dict, columnas_reales: dict) -> list[str]:
    descripcion = nodo["description"].strip()
    if not descripcion:
        raise ValueError(f"{nodo['name']} no tiene descripción en los .yml")
    lineas = [f"### {nodo['name']}", "", descripcion, ""]
    lineas += ["| Columna | Tipo | Descripción |", "|---|---|---|"]
    for real in sorted(columnas_reales.values(), key=lambda c: c["index"]):
        documentada = nodo["columns"].get(real["name"], {}).get("description", "")
        if not documentada:
            raise ValueError(f"{nodo['name']}.{real['name']} no tiene descripción en los .yml")
        lineas.append(f"| `{real['name']}` | {real['type']} | {en_una_linea(documentada)} |")
    return [*lineas, ""]


def generar(manifest: dict, catalog: dict) -> str:
    reales = catalog["nodes"] | catalog["sources"]
    nodos = {
        llave: nodo
        for llave, nodo in (manifest["nodes"] | manifest["sources"]).items()
        if nodo["resource_type"] in ("model", "seed", "source")
    }
    if faltantes := nodos.keys() - reales.keys():
        raise ValueError(f"Sin construir en el warehouse: {sorted(faltantes)}. Corre `make all`.")
    if ajenas := {nodo["schema"] for nodo in nodos.values()} - CAPAS.keys():
        raise ValueError(f"Esquemas sin sección en el diccionario: {sorted(ajenas)}")

    lineas = [
        "# Diccionario de datos",
        "",
        "Generado con `make docs` a partir de los `.yml` de dbt. No se edita a mano.",
        "",
    ]
    for capa, resumen in CAPAS.items():
        lineas += [f"## {capa}", "", resumen, ""]
        for llave, nodo in sorted(nodos.items(), key=lambda par: par[1]["name"]):
            if nodo["schema"] == capa:
                lineas += describir_tabla(nodo, reales[llave]["columns"])
    return "\n".join(lineas).rstrip() + "\n"


def main() -> None:
    manifest, catalog = (
        json.loads((TARGET / nombre).read_text(encoding="utf-8"))
        for nombre in ("manifest.json", "catalog.json")
    )
    SALIDA.write_text(generar(manifest, catalog), encoding="utf-8", newline="\n")
    print(f"Escrito {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
