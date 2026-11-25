# ELT de afluencia diaria del Metrobús CDMX

Pipeline **ELT** con **DuckDB** y **dbt**: descarga los datos abiertos del Metrobús, los carga
crudos a un warehouse local y los transforma ahí mismo con SQL versionado y probado.
No necesita servidores ni Docker.

> **Estado:** en construcción por fases.

| Fase | Estado |
|---|---|
| 1. Andamiaje | Lista |
| 2. Extract | Lista |
| 3. Perfilado | Lista |
| 4. Load | Lista |
| 5. Staging (dbt) | Lista |
| 6. Intermediate (dbt) | Lista |
| 7. Marts (dbt) | Lista |
| 8. Análisis | Lista |
| 9. Documentación y calidad | Lista |
| 10. CI y cierre | Pendiente |

## Cómo ejecutarlo

Requisitos: Git, Python 3.12 o 3.13 y `make` (en Windows: `winget install ezwinports.make`).

```bash
make setup     # entorno virtual y dependencias
make all       # setup + extract + load + transform + test
```

## Qué dicen los datos

Datos hasta octubre de 2026. Las consultas están en [analysis/sql](analysis/sql) y las gráficas se
regeneran con `make analysis`.

**El sistema ya superó su nivel previo a la pandemia.** Cayó 76 % en mayo de 2020 frente a mayo de
2019. El máximo es octubre de 2024, con 1.52 millones de pasajeros por día.

![Tendencia mensual de pasajeros por día, 2005 a 2026](docs/img/tendencia_mensual.png)

**La recuperación es desigual.** En octubre de 2026 las líneas 2, 3, 4 y 5 igualan o superan su nivel de
2019; las líneas 1, 6 y 7 siguen por debajo.

![Índice de pasajeros por línea, 2019 = 100](docs/img/recuperacion_por_linea.png)

**El domingo viaja la mitad que entre semana.** La Línea 4 es la excepción del sábado: mueve lo mismo
que de lunes a viernes.

![Pasajeros por día de la semana y por línea](docs/img/patron_semanal.png)

| Línea | Pasajeros en 2025 | % del sistema | Cambio contra 2019 |
|---|---:|---:|---:|
| 1 | 151,446,701 | 29.7 % | −3.7 % |
| 5 | 86,312,142 | 16.9 % | +177.8 % |
| 2 | 70,024,988 | 13.7 % | +12.8 % |
| 6 | 62,471,033 | 12.3 % | −9.8 % |
| 3 | 61,388,894 | 12.0 % | +5.0 % |
| 7 | 45,434,533 | 8.9 % | +6.1 % |
| 4 | 32,777,644 | 6.4 % | +40.1 % |

## Arquitectura

CSV del portal → `data/raw` → esquema `raw` de DuckDB → staging → intermediate → marts (dbt). El
diagrama y las decisiones están en [docs/architecture.md](docs/architecture.md).

![Linaje de los modelos dbt](docs/img/linaje_dbt.png)

- [Diccionario de datos](docs/data_dictionary.md)
- [Perfil de los datos crudos](docs/data_profile.md)
- `make docs` genera el sitio de dbt; para verlo: `dbt docs serve --profiles-dir .` desde
  `dbt_metrobus`, con el entorno virtual activo.
- `make lint` revisa el estilo de Python (ruff) y SQL (sqlfluff).

## Fuente de datos

[Afluencia diaria de Metrobús CDMX](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-de-metrobus-cdmx),
Secretaría de Movilidad (SEMOVI), Portal de Datos Abiertos de la Ciudad de México.
Licencia de los datos: **CC-BY-4.0-ESP**. El código de este repositorio es MIT.

## Cómo se hizo

Proyecto desarrollado en *pair programming* con [Claude Code](https://claude.com/claude-code).
Yo definí la arquitectura, las reglas de negocio y los criterios de aceptación, y revisé cada fase.
