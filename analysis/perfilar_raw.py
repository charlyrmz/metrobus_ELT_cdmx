"""Perfila los CSV crudos con DuckDB. Reproduce las cifras de docs/data_profile.md.

Uso: python analysis/perfilar_raw.py   (requiere haber corrido `make extract`)
"""

import sys

import duckdb

from metrobus_elt import config
from metrobus_elt.extract import load_manifest

# Todo se lee como texto y se convierte aquí, para ver los valores tal como llegan.
VISTA = """
create view {tabla} as
select * replace (cast(fecha as date) as fecha),
       cast(regexp_extract(linea, '[0-9]+') as integer) as num_linea,
       try_cast(nullif(afluencia, 'NaN') as double) as valor
from (select *, row_number() over () as fila from read_csv(?, all_varchar = true, header = true))
"""

CONSULTAS_POR_TABLA = {
    "Filas, rango de fechas y días distintos contra los esperados": """
        select count(*) as filas, min(fecha) as desde, max(fecha) as hasta,
               count(distinct fecha) as dias,
               date_diff('day', min(fecha), max(fecha)) + 1 as dias_esperados
        from {t}""",
    "Llaves duplicadas": """
        select count(*) - count(distinct ({llave})) as duplicados from {t}""",
    "Filas por día": """
        select filas, count(*) as dias
        from (select fecha, count(*) as filas from {t} group by 1) group by 1""",
    "Formas de escribir la línea": """
        select regexp_replace(linea, '[0-9]+', 'N') as forma, min(fecha) as desde,
               max(fecha) as hasta, count(*) as filas from {t} group by 1 order by 2""",
    "Formatos de afluencia": """
        select regexp_replace(afluencia, '[0-9]+', '9', 'g') as formato, count(*) as filas,
               min(fecha) as desde, max(fecha) as hasta from {t} group by 1 order by 2 desc""",
    "Columnas mes y anio que contradicen a fecha": """
        select count(*) as filas from {t}
        where cast(anio as integer) <> year(fecha)
           or mes <> ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto',
                      'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'][month(fecha)]""",
}

CONSULTAS = {
    "Simple por línea: NaN, primer dato y extremos": """
        select num_linea, count(*) filter (valor is null) as nan,
               min(fecha) filter (valor is not null) as primer_dato,
               max(fecha) filter (valor is null) as ultimo_nan,
               min(valor) as minimo, median(valor) as mediana, max(valor) as maximo
        from simple group by 1 order by 1""",
    "Medios de acceso (Desglosada)": """
        select tipo_pago, count(*) as filas, min(valor) as minimo, max(valor) as maximo
        from desglosada group by 1""",
    "Traslape: Simple contra suma de Desglosada": """
        with total as (select fecha, num_linea, sum(valor) as suma from desglosada group by 1, 2)
        select year(fecha) as anio, count(*) as pares,
               count(*) filter (valor is null or suma is null) as sin_pareja,
               count(*) filter (abs(valor - suma) >= 0.001) as distintos,
               max(abs(valor - suma)) as max_diferencia
        from (select * from simple where fecha >= date '2021-01-01')
        full join total using (fecha, num_linea) group by 1 order by 1""",
    "Afluencia con decimales": """
        select num_linea, count(*) as filas, min(fecha) as desde, max(fecha) as hasta
        from simple where afluencia like '%.%' group by 1""",
    "Atípicos: cociente contra la mediana de 9 semanas (misma línea y día de semana)": """
        with base as (
            select fecha, num_linea, valor,
                   median(valor) over (partition by num_linea, dayofweek(fecha) order by fecha
                                       rows between 4 preceding and 4 following) as mediana
            from simple where valor is not null)
        select *, round(valor / mediana, 2) as cociente from base
        where valor / mediana < 0.15 or valor / mediana > 2 order by cociente""",
    "Línea 7: gratuidad mensual": """
        select cast(date_trunc('month', fecha) as date) as mes,
               round(avg(valor) filter (tipo_pago = 'Gratuidad')) as gratuidad,
               round(avg(valor) filter (tipo_pago = 'Prepago')) as prepago
        from desglosada where num_linea = 7 and fecha between '2023-08-01' and '2024-09-30'
        group by 1 order by 1""",
}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    manifest = load_manifest(config.RAW_DIR)
    if not manifest:
        sys.exit("No hay datos en data/raw/. Corre primero: make extract")

    connection = duckdb.connect()

    def show(titulo: str, sql: str) -> None:
        print(f"\n## {titulo}")
        connection.sql(sql).show(max_rows=60, max_width=200)

    for tabla, llave in (
        ("simple", "fecha, num_linea"),
        ("desglosada", "fecha, num_linea, tipo_pago"),
    ):
        archivo = config.RAW_DIR / manifest[f"afluencia_{tabla}"]["file"]
        # DuckDB no admite parámetros dentro de CREATE VIEW; la ruta viene del manifiesto propio.
        ruta = "'" + str(archivo).replace("'", "''") + "'"
        connection.execute(VISTA.format(tabla=tabla).replace("?", ruta))
        print(f"\n# {archivo.name}")
        for titulo, sql in CONSULTAS_POR_TABLA.items():
            show(titulo, sql.format(t=tabla, llave=llave))

    print("\n# Análisis conjunto")
    for titulo, sql in CONSULTAS.items():
        show(titulo, sql)


if __name__ == "__main__":
    main()
