"""Falla si algún DAG tiene errores de importación o si falta metrobus_mensual.

Corre dentro de la imagen de Airflow (job `airflow` de la CI). Carga los DAGs como lo hace el
dag-processor, pero sin base de datos de metadatos. Uso:

    PYTHONPATH=/opt/proyecto/dags python airflow/validar_dags.py /opt/proyecto/dags

PYTHONPATH imita al dag-processor, que agrega la carpeta de DAGs a sys.path (por eso
`from avisos import ...` funciona en Airflow).
"""

import sys

from airflow.dag_processing.dagbag import DagBag

DAG_ESPERADO = "metrobus_mensual"


def main(carpeta: str) -> int:
    bolsa = DagBag(dag_folder=carpeta)
    for archivo, error in bolsa.import_errors.items():
        print(f"Error de importación en {archivo}:\n{error}", file=sys.stderr)
    if DAG_ESPERADO not in bolsa.dags:
        print(f"No se encontró el DAG {DAG_ESPERADO}", file=sys.stderr)
        return 1
    if bolsa.import_errors:
        return 1
    print(f"DAGs sin errores: {sorted(bolsa.dags)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
