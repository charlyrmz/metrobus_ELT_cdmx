# ELT de afluencia diaria del Metrobús CDMX

Pipeline **ELT** con **DuckDB** y **dbt**: descarga los datos abiertos del Metrobús, los carga
crudos a un warehouse local y los transforma ahí mismo con SQL versionado y probado.
No necesita servidores ni Docker.

> **Estado:** en construcción por fases.

| Fase | Estado |
|---|---|
| 1. Andamiaje | Lista |
| 2. Extract | Pendiente |
| 3. Perfilado | Pendiente |
| 4. Load | Pendiente |
| 5–7. Modelos dbt (staging, intermediate, marts) | Pendiente |
| 8. Análisis | Pendiente |
| 9–10. Documentación y CI | Pendiente |

## Cómo ejecutarlo

Requisitos: Git, Python 3.11 a 3.13 y `make` (en Windows: `winget install ezwinports.make`).

```bash
make setup     # entorno virtual y dependencias
make all       # setup + extract + load + transform + test
```

## Fuente de datos

[Afluencia diaria de Metrobús CDMX](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-de-metrobus-cdmx),
Secretaría de Movilidad (SEMOVI), Portal de Datos Abiertos de la Ciudad de México.
Licencia de los datos: **CC-BY-4.0-ESP**. El código de este repositorio es MIT.
