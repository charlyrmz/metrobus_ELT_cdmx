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
| 7. Marts (dbt) | Pendiente |
| 8. Análisis | Pendiente |
| 9–10. Documentación y CI | Pendiente |

## Cómo ejecutarlo

Requisitos: Git, Python 3.12 o 3.13 y `make` (en Windows: `winget install ezwinports.make`).

```bash
make setup     # entorno virtual y dependencias
make all       # setup + extract + load + transform + test
```

## Fuente de datos

[Afluencia diaria de Metrobús CDMX](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-de-metrobus-cdmx),
Secretaría de Movilidad (SEMOVI), Portal de Datos Abiertos de la Ciudad de México.
Licencia de los datos: **CC-BY-4.0-ESP**. El código de este repositorio es MIT.

## Cómo se hizo

Proyecto desarrollado en *pair programming* con [Claude Code](https://claude.com/claude-code).
Yo definí la arquitectura, las reglas de negocio y los criterios de aceptación, y revisé cada fase.
