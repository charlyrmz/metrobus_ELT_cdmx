"""Responde cuatro preguntas con SQL sobre los marts y guarda tres gráficas en docs/img/.

Las consultas viven en analysis/sql/: Python solo las ejecuta y dibuja. Toda la lógica está en SQL.

Uso: make analysis   (requiere haber corrido `make all`)
"""

import sys
from datetime import date
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")  # Sin ventana: funciona igual en un servidor que en una laptop.

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from metrobus_elt import config

SQL_DIR = Path(__file__).parent / "sql"
IMG_DIR = config.PROJECT_ROOT / "docs" / "img"

FONDO, TINTA, TINTA_2, REJILLA = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
AZUL, NARANJA, GRIS = "#2a78d6", "#eb6834", "#c3c2b7"

plt.rcParams.update(
    {
        "figure.facecolor": FONDO,
        "axes.facecolor": FONDO,
        "savefig.facecolor": FONDO,
        "font.size": 11,
        "text.color": TINTA,
        "axes.labelcolor": TINTA_2,
        "xtick.color": TINTA_2,
        "ytick.color": TINTA_2,
        "axes.edgecolor": REJILLA,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": REJILLA,
        "grid.linewidth": 1,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "lines.linewidth": 2,
        "lines.solid_capstyle": "round",
    }
)

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def consultar(connection: duckdb.DuckDBPyConnection, nombre: str) -> list[dict]:
    result = connection.execute((SQL_DIR / f"{nombre}.sql").read_text(encoding="utf-8"))
    columns = [column[0] for column in result.description]
    return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]


def titulos(figure: plt.Figure, titulo: str, subtitulo: str) -> None:
    """El título dice la conclusión; el subtítulo, qué se está midiendo."""
    figure.text(0.02, 0.965, titulo, fontsize=15, fontweight="bold", va="top")
    figure.text(0.02, 0.895, subtitulo, fontsize=11, color=TINTA_2, va="top")


def pie(figure: plt.Figure, texto: str = "") -> None:
    fuente = "Fuente: SEMOVI, Portal de Datos Abiertos CDMX (CC-BY-4.0-ESP). Elaboración propia."
    figure.text(0.02, 0.015, f"{texto} {fuente}".strip(), fontsize=8.5, color=TINTA_2)


def guardar(figure: plt.Figure, nombre: str) -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    # Sin metadatos de versión: el mismo dato produce el mismo archivo.
    figure.savefig(IMG_DIR / nombre, dpi=150, metadata={"Software": None})
    plt.close(figure)
    print(f"  -> docs/img/{nombre}")


def mes_texto(fecha: date) -> str:
    return f"{MESES[fecha.month - 1]} {fecha.year}"


def millones(valor: float, _=None) -> str:
    return f"{valor / 1e6:.1f} M" if valor else "0"


def grafica_tendencia(filas: list[dict]) -> None:
    meses = [f["inicio_mes"] for f in filas]
    valores = [f["promedio_diario"] for f in filas]
    por_mes = {f["inicio_mes"]: f["promedio_diario"] for f in filas}

    minimo = min(
        (f for f in filas if f["inicio_mes"].year == 2020), key=lambda f: f["promedio_diario"]
    )
    maximo = max(filas, key=lambda f: f["promedio_diario"])
    ultimo = filas[-1]
    mes_base = date(2019, ultimo["inicio_mes"].month, 1)
    cambio = 100 * (ultimo["promedio_diario"] / por_mes[mes_base] - 1)
    comparacion = f"{abs(cambio):.0f} % {'más' if cambio >= 0 else 'menos'}"

    figure, axes = plt.subplots(figsize=(11, 5.6))
    figure.subplots_adjust(left=0.07, right=0.95, top=0.82, bottom=0.13)
    axes.grid(axis="x", visible=False)
    axes.plot(meses, valores, color=AZUL)
    axes.fill_between(meses, valores, color=AZUL, alpha=0.10, linewidth=0)

    # Las líneas nuevas explican buena parte de los escalones de crecimiento.
    for anterior, actual in zip(filas, filas[1:], strict=False):
        if actual["lineas_con_datos"] > anterior["lineas_con_datos"]:
            x = actual["inicio_mes"]
            axes.plot([x, x], [0, 35_000], color=TINTA_2, linewidth=1.5)
            axes.annotate(
                f"L{actual['lineas_con_datos']}",
                (x, 35_000),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                fontsize=9,
                color=TINTA_2,
            )

    for punto, texto, desplazamiento, alineacion in (
        (
            minimo,
            f"{mes_texto(minimo['inicio_mes'])}\n{millones(minimo['promedio_diario'])}",
            (10, -4),
            "left",
        ),
        (
            maximo,
            f"Máximo: {mes_texto(maximo['inicio_mes'])}\n{millones(maximo['promedio_diario'])}",
            (0, 9),
            "right",
        ),
    ):
        axes.plot(
            punto["inicio_mes"],
            punto["promedio_diario"],
            "o",
            color=AZUL,
            markersize=9,
            markeredgecolor=FONDO,
            markeredgewidth=2,
        )
        axes.annotate(
            texto,
            (punto["inicio_mes"], punto["promedio_diario"]),
            xytext=desplazamiento,
            textcoords="offset points",
            ha=alineacion,
            va="bottom" if punto is maximo else "top",
            fontsize=10,
        )

    axes.set_ylim(0, 1.75e6)
    axes.set_xlim(meses[0], date(ultimo["inicio_mes"].year + 1, 3, 1))
    axes.yaxis.set_major_formatter(FuncFormatter(millones))
    titulos(
        figure,
        f"El Metrobús mueve {comparacion} pasajeros que antes de la pandemia",
        "Pasajeros por día, promedio mensual de todas las líneas. "
        f"El título compara {mes_texto(meses[-1])} con {mes_texto(mes_base)}",
    )
    pie(figure, "L2 a L7: mes del primer dato de cada línea.")
    guardar(figure, "tendencia_mensual.png")


def grafica_recuperacion(filas: list[dict]) -> None:
    lineas = sorted({(f["linea_id"], f["linea"]) for f in filas})
    series = {
        linea_id: [(f["inicio_mes"], f["indice_2019"]) for f in filas if f["linea_id"] == linea_id]
        for linea_id, _ in lineas
    }
    ultimo_mes = max(f["inicio_mes"] for f in filas)
    encima = sum(1 for serie in series.values() if serie[-1][1] >= 100)
    mayor_id, mayor = max(lineas, key=lambda linea: series[linea[0]][-1][1])
    veces = series[mayor_id][-1][1] / 100

    # Siete líneas en un solo eje serían ilegibles: un panel por línea, con las demás en gris.
    figure, grid = plt.subplots(2, 4, figsize=(11, 6.2), sharex=True, sharey=True)
    figure.subplots_adjust(left=0.06, right=0.97, top=0.79, bottom=0.10, hspace=0.28, wspace=0.10)
    for axes, (linea_id, linea) in zip(grid.flat, lineas, strict=False):
        axes.grid(axis="x", visible=False)
        for otra, serie in series.items():
            if otra != linea_id:
                axes.plot(*zip(*serie, strict=True), color=GRIS, linewidth=0.8, alpha=0.7)
        axes.axhline(100, color=TINTA_2, linewidth=1)
        axes.plot(*zip(*series[linea_id], strict=True), color=AZUL)
        mes, valor = series[linea_id][-1]
        axes.plot(
            mes, valor, "o", color=AZUL, markersize=7, markeredgecolor=FONDO, markeredgewidth=1
        )
        axes.set_title(
            f"{linea.capitalize()}   {valor:.0f}", loc="left", fontsize=11, fontweight="bold"
        )
        axes.set_xlim(date(2019, 1, 1), date(ultimo_mes.year + 1, 2, 1))
        axes.set_ylim(0, 340)
        axes.set_yticks([0, 100, 200, 300])
        axes.set_xticks([date(anio, 1, 1) for anio in (2020, 2022, 2024, 2026)])
        axes.set_xticklabels(["2020", "2022", "2024", "2026"])

    leyenda = grid.flat[-1]
    leyenda.axis("off")
    for y, color, grosor, texto in (
        (0.80, AZUL, 2, "Línea del panel"),
        (0.62, GRIS, 1, "Las demás líneas"),
        (0.44, TINTA_2, 1, "Mismo mes de 2019 = 100"),
    ):
        leyenda.plot(
            [0.02, 0.16], [y, y], color=color, linewidth=grosor, transform=leyenda.transAxes
        )
        leyenda.text(
            0.21, y, texto, transform=leyenda.transAxes, va="center", fontsize=10, color=TINTA_2
        )
    leyenda.text(
        0.02,
        0.24,
        f"El número es el valor\nde {mes_texto(ultimo_mes)}",
        transform=leyenda.transAxes,
        va="center",
        fontsize=10,
        color=TINTA_2,
    )
    for axes in grid[0]:
        axes.tick_params(labelbottom=False)

    titulos(
        figure,
        f"{encima} de {len(lineas)} líneas igualan o superan su nivel de 2019; "
        f"la {mayor.capitalize()} lo multiplica por {veces:.1f}",
        "Pasajeros por día contra el mismo mes de 2019 (índice, 2019 = 100)",
    )
    pie(figure)
    guardar(figure, "recuperacion_por_linea.png")


def grafica_semana(filas: list[dict]) -> None:
    sistema = [f for f in filas if f["linea"] is None]
    por_linea: dict[str, dict[int, float]] = {}
    for fila in filas:
        if fila["linea"] is not None:
            por_linea.setdefault(fila["linea"], {})[fila["dia_semana"]] = fila[
                "pct_de_lunes_a_viernes"
            ]
    anio = filas[0]["anio"]
    domingo = next(f["pct_de_lunes_a_viernes"] for f in sistema if f["dia_semana"] == 7)

    figure, (izquierda, derecha) = plt.subplots(1, 2, figsize=(11, 5.4), width_ratios=(1, 1.1))
    figure.subplots_adjust(left=0.07, right=0.97, top=0.74, bottom=0.13, wspace=0.24)

    izquierda.grid(axis="x", visible=False)
    izquierda.bar(range(7), [f["promedio"] for f in sistema], width=0.5, color=AZUL)
    izquierda.set_xticks(range(7), [f["nombre_dia"][:3] for f in sistema])
    izquierda.set_ylim(0, 1.8e6)
    izquierda.yaxis.set_major_formatter(FuncFormatter(millones))
    for indice in (3, 5, 6):  # Solo el día más alto y el fin de semana.
        valor = sistema[indice]["promedio"]
        izquierda.annotate(
            f"{valor / 1e6:.2f} M",
            (indice, valor),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            fontsize=10,
        )
    izquierda.set_title(
        "Sistema: pasajeros por día", loc="left", fontsize=11, fontweight="bold", pad=24
    )

    nombres = sorted(por_linea, reverse=True)
    derecha.grid(axis="y", visible=False)
    derecha.axvline(100, color=TINTA_2, linewidth=1)
    for y, nombre in enumerate(nombres):
        derecha.plot([por_linea[nombre][7], por_linea[nombre][6]], [y, y], color=GRIS, zorder=1)
    for dia, color, etiqueta in ((6, AZUL, "Sábado"), (7, NARANJA, "Domingo")):
        derecha.scatter(
            [por_linea[n][dia] for n in nombres],
            range(len(nombres)),
            s=85,
            color=color,
            edgecolor=FONDO,
            linewidth=2,
            zorder=2,
            label=etiqueta,
        )
    derecha.set_yticks(range(len(nombres)), [n.capitalize() for n in nombres])
    derecha.set_xlim(40, 108)
    derecha.set_ylim(-0.6, len(nombres) - 0.1)
    derecha.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f} %"))
    derecha.set_title(
        "Por línea: fin de semana (lunes a viernes = 100 %)",
        loc="left",
        fontsize=11,
        fontweight="bold",
        pad=24,
    )
    derecha.legend(
        loc="lower left",
        bbox_to_anchor=(-0.02, 1.0),
        ncols=2,
        frameon=False,
        handletextpad=0.2,
        columnspacing=1.2,
        labelcolor=TINTA_2,
        borderaxespad=0,
    )

    titulos(
        figure,
        f"El domingo viaja el {domingo:.0f} % de la gente de un día entre semana",
        f"Promedio de {anio} sin festivos ni días atípicos",
    )
    pie(figure)
    guardar(figure, "patron_semanal.png")


def imprimir(titulo: str, filas: list[dict]) -> None:
    print(f"\n{titulo}")
    print(" | ".join(filas[0]))
    for fila in filas:
        print(
            " | ".join(
                f"{v:,.1f}"
                if isinstance(v, float)
                else f"{v:,}"
                if isinstance(v, int) and v > 9999
                else str(v)
                for v in fila.values()
            )
        )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if not config.DUCKDB_PATH.exists():
        sys.exit("No existe el warehouse. Corre primero: make all")

    with duckdb.connect(str(config.DUCKDB_PATH), read_only=True) as connection:
        tendencia = consultar(connection, "01_tendencia_mensual")
        recuperacion = consultar(connection, "02_recuperacion_pandemia")
        lineas = consultar(connection, "03_comparacion_lineas")
        semana = consultar(connection, "04_patron_semanal")

    imprimir("1. Tendencia mensual (últimos 12 meses)", tendencia[-12:])
    ultimo_mes = max(f["inicio_mes"] for f in recuperacion)
    imprimir(
        "2. Recuperación, último mes", [f for f in recuperacion if f["inicio_mes"] == ultimo_mes]
    )
    imprimir("3. Comparación entre líneas", lineas)
    imprimir("4. Patrón semanal del sistema", [f for f in semana if f["linea"] is None])

    print("\nGráficas:")
    grafica_tendencia(tendencia)
    grafica_recuperacion(recuperacion)
    grafica_semana(semana)


if __name__ == "__main__":
    main()
