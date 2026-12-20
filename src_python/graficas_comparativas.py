"""
Fase C (paso 7): resumen y gráficas comparativas a partir de results/resultado.csv.

Compara en tres dimensiones:
  - algoritmo      (Dijkstra, BFS, DFS),
  - criterio       (base, sin_generacion, solo_tipos),
  - config_pesos   (base, habilidades_dominantes).

Genera:
  - results/resumen.csv: una fila por combinación criterio × configuración × algoritmo
    (18 filas) con medias, medianas y comparaciones.
  - results/figuras/graficas/:
      1_algoritmos_por_consulta.png  Dijkstra vs BFS vs DFS en cada consulta
                                     (criterio y pesos base).
      2_panorama.png                 los 3 algoritmos en las 6 combinaciones
                                     criterio × pesos (sale del resumen).
      3_criterios_dijkstra.png       Dijkstra en cada consulta con los 3 criterios.
      4_pesos_dijkstra.png           Dijkstra con pesos base frente a habilidades
                                     dominantes; ★ = cambia el camino.

El tiempo solo vale en orden de magnitud (varía con el ordenador y entre ejecuciones);
caminos, costes y nodos visitados son siempre idénticos.

Uso (desde la raíz, después de `make run`):
    python src_python/graficas_comparativas.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja a fichero, sin abrir ventanas
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from visualizacion import nombre_visible

RUTA_RESULTADOS = Path("results/resultado.csv")
RUTA_RESUMEN = Path("results/resumen.csv")
CARPETA_GRAFICAS = Path("results/figuras/graficas")

# Orden fijo para que la tabla salga siempre igual (reproducible).
ORDEN_CRITERIOS = ["base", "sin_generacion", "solo_tipos"]
ORDEN_CONFIGS = ["base", "habilidades_dominantes"]
ORDEN_ALGORITMOS = ["Dijkstra", "BFS", "DFS"]

CLAVE_CONSULTA = ["origen", "destino"]

# Colores: un color fijo por algoritmo en todas las gráficas (azul, naranja, aguamarina:
# paleta categórica distinguible también con daltonismo). Las gráficas que solo muestran
# Dijkstra usan tonos de su azul.
COLOR_ALGORITMO = {"Dijkstra": "#257de0", "BFS": "#f47230", "DFS": "#00b894"}
COLOR_CRITERIO = {"base": "#a9cdf5", "sin_generacion": "#257de0", "solo_tipos": "#0b3f80"}
COLOR_CONFIG = {"base": "#a9cdf5", "habilidades_dominantes": "#0b3f80"}
NOMBRE_CRITERIO = {"base": "base", "sin_generacion": "sin generación", "solo_tipos": "solo tipos"}
NOMBRE_CONFIG = {"base": "pesos base", "habilidades_dominantes": "hab. dominantes"}
COLOR_TEXTO = "#191919"
COLOR_TEXTO_SECUNDARIO = "#666666"
NOTA_TIEMPO = ("Tiempo: media de 100 repeticiones; varía con el ordenador, "
               "solo vale el orden de magnitud.")

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#bbbbbb",
    "axes.labelcolor": COLOR_TEXTO,
    "xtick.color": COLOR_TEXTO_SECUNDARIO,
    "ytick.color": COLOR_TEXTO_SECUNDARIO,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": "#e6e6e6",
    "axes.axisbelow": True,
})


def cargar_resultados() -> pd.DataFrame:
    """Lee el CSV de C++ y comprueba que tiene lo necesario."""
    if not RUTA_RESULTADOS.exists():
        raise SystemExit(f"❌ No existe {RUTA_RESULTADOS}. Ejecuta antes `make run` desde la raíz.")
    datos = pd.read_csv(RUTA_RESULTADOS, sep=";")
    return datos


def anadir_comparaciones(datos: pd.DataFrame) -> pd.DataFrame:
    """Añade a cada fila columnas que la comparan con su referencia:
    - coste_dijkstra: coste de Dijkstra en la misma consulta, criterio y pesos
      (es el mínimo posible, así que sirve de referencia).
    - es_coste_minimo: el algoritmo ha encontrado un camino de coste mínimo.
    - sobrecoste_pct: cuánto más caro es que Dijkstra, en %. Vacío si el coste de
      Dijkstra es 0 (origen = destino), porque no se puede dividir.
    - cambia_vs_pesos_base: el camino es distinto del que da la configuración de pesos
      base (mismo criterio y algoritmo).
    - cambia_vs_criterio_base: el camino es distinto del que da el criterio base
      (misma configuración y algoritmo)."""
    datos = datos.copy()

    # Referencia: Dijkstra en la misma consulta, criterio y configuración.
    dijkstra = (datos[datos["algoritmo"] == "Dijkstra"]
                [["criterio", "config_pesos"] + CLAVE_CONSULTA + ["coste_total"]]
                .rename(columns={"coste_total": "coste_dijkstra"}))
    datos = datos.merge(dijkstra, on=["criterio", "config_pesos"] + CLAVE_CONSULTA, how="left")
    datos["es_coste_minimo"] = (datos["coste_total"] - datos["coste_dijkstra"]).abs() < 1e-9
    hay_referencia = datos["coste_dijkstra"] > 0
    datos["sobrecoste_pct"] = float("nan")  # NaN = vacío; la media lo ignora
    datos.loc[hay_referencia, "sobrecoste_pct"] = (
        100 * (datos.loc[hay_referencia, "coste_total"] / datos.loc[hay_referencia, "coste_dijkstra"] - 1))

    # Camino con pesos base (mismo criterio y algoritmo).
    con_pesos_base = (datos[datos["config_pesos"] == "base"]
                      [["criterio", "algoritmo"] + CLAVE_CONSULTA + ["camino"]]
                      .rename(columns={"camino": "camino_pesos_base"}))
    datos = datos.merge(con_pesos_base, on=["criterio", "algoritmo"] + CLAVE_CONSULTA, how="left")
    datos["cambia_vs_pesos_base"] = datos["camino"] != datos["camino_pesos_base"]

    # Camino con criterio base (misma configuración y algoritmo).
    con_criterio_base = (datos[datos["criterio"] == "base"]
                         [["config_pesos", "algoritmo"] + CLAVE_CONSULTA + ["camino"]]
                         .rename(columns={"camino": "camino_criterio_base"}))
    datos = datos.merge(con_criterio_base, on=["config_pesos", "algoritmo"] + CLAVE_CONSULTA, how="left")
    datos["cambia_vs_criterio_base"] = datos["camino"] != datos["camino_criterio_base"]
    return datos


def calcular_resumen(datos: pd.DataFrame) -> pd.DataFrame:
    """Una fila por criterio × configuración × algoritmo, en orden fijo."""
    grupos = datos.groupby(["criterio", "config_pesos", "algoritmo"], sort=False)
    resumen = grupos.agg(
        consultas=("coste_total", "size"),
        coste_medio=("coste_total", "mean"),
        coste_mediana=("coste_total", "median"),
        sobrecoste_medio_pct=("sobrecoste_pct", "mean"),
        veces_coste_minimo=("es_coste_minimo", "sum"),
        saltos_medio=("longitud_saltos", "mean"),
        saltos_mediana=("longitud_saltos", "median"),
        nodos_visitados_medio=("nodos_visitados", "mean"),
        nodos_visitados_mediana=("nodos_visitados", "median"),
        tiempo_medio_ms=("tiempo_ms", "mean"),
        caminos_distintos_vs_pesos_base=("cambia_vs_pesos_base", "sum"),
        caminos_distintos_vs_criterio_base=("cambia_vs_criterio_base", "sum"),
    ).reset_index()

    # Orden fijo: criterio, configuración y algoritmo como en el resto del proyecto.
    for columna, orden in [("criterio", ORDEN_CRITERIOS), ("config_pesos", ORDEN_CONFIGS),
                           ("algoritmo", ORDEN_ALGORITMOS)]:
        resumen[columna] = pd.Categorical(resumen[columna], categories=orden, ordered=True)
    resumen = resumen.sort_values(["criterio", "config_pesos", "algoritmo"]).reset_index(drop=True)

    # Redondeo: 2 decimales; el tiempo con 4 porque son fracciones de milisegundo.
    columnas_2 = ["coste_medio", "coste_mediana", "sobrecoste_medio_pct", "saltos_medio",
                  "saltos_mediana", "nodos_visitados_medio", "nodos_visitados_mediana"]
    resumen[columnas_2] = resumen[columnas_2].round(2)
    resumen["tiempo_medio_ms"] = resumen["tiempo_medio_ms"].round(4)
    return resumen


def imprimir_resumen(resumen: pd.DataFrame) -> None:
    """Muestra en consola una versión corta de la tabla."""
    columnas = ["criterio", "config_pesos", "algoritmo", "coste_medio", "sobrecoste_medio_pct",
                "veces_coste_minimo", "saltos_medio", "nodos_visitados_medio", "tiempo_medio_ms"]
    with pd.option_context("display.width", 200, "display.max_columns", None):
        print(resumen[columnas].to_string(index=False))




# --------------------------------------------------------------------------------------
# Gráficas
# --------------------------------------------------------------------------------------

def orden_consultas(datos: pd.DataFrame) -> list[tuple[str, str]]:
    """Consultas en el orden de entrada.txt (el del CSV)."""
    return list(datos[CLAVE_CONSULTA].drop_duplicates().itertuples(index=False, name=None))


def etiqueta_consulta(consulta: tuple[str, str]) -> str:
    return f"{nombre_visible(consulta[0])} → {nombre_visible(consulta[1])}"


def barras_agrupadas(ax, etiquetas: list[str], series: dict[str, list[float]],
                     colores: dict[str, str], nombres: dict[str, str] | None = None) -> None:
    """Barras agrupadas: un grupo por etiqueta y una barra por serie, con un hueco
    blanco entre barras vecinas."""
    n_series = len(series)
    ancho = 0.8 / n_series
    x = np.arange(len(etiquetas))
    for i, (clave, valores) in enumerate(series.items()):
        desplazamiento = (i - (n_series - 1) / 2) * ancho
        ax.bar(x + desplazamiento, valores, width=ancho, color=colores[clave],
               edgecolor="white", linewidth=1,
               label=nombres[clave] if nombres else clave)
    ax.set_xticks(x)
    ax.set_xticklabels(etiquetas)


def barras_horizontales(ax, series: dict[str, list[float]], colores: dict[str, str],
                        nombres: dict[str, str] | None = None, formato: str = "{:g}",
                        extras: dict[tuple[str, int], str] | None = None) -> None:
    """Una fila por consulta y una barra por serie, con su valor escrito al final. 'extras'
    añade texto detrás del valor de una barra concreta: (serie, nº de fila) -> texto."""
    extras = extras or {}
    grosor = 0.8 / len(series)
    for i, (clave, valores) in enumerate(series.items()):
        y = np.arange(len(valores)) + (i - (len(series) - 1) / 2) * grosor
        ax.barh(y, valores, height=grosor, color=colores[clave], edgecolor="white", linewidth=1,
                label=nombres[clave] if nombres else clave)
        for fila, valor in enumerate(valores):
            # Un valor 0 no tiene barra: su texto va pegado al eje (en escala log no hay 0).
            x, sistema = ((valor, "data") if valor > 0 else (0, ax.get_yaxis_transform()))
            ax.annotate(formato.format(valor) + extras.get((clave, fila), ""), (x, y[fila]),
                        xycoords=sistema, xytext=(3, 0), textcoords="offset points",
                        va="center", fontsize=8.5, color=COLOR_TEXTO)


def preparar_filas(ejes, consultas: list[tuple[str, str]]) -> None:
    """Una fila por consulta, con los nombres en horizontal a la izquierda del primer panel
    y la primera consulta arriba. Los paneles deben compartir el eje Y."""
    ejes[0].set_yticks(range(len(consultas)), [etiqueta_consulta(c) for c in consultas],
                       fontsize=11, color=COLOR_TEXTO)
    ejes[0].set_ylim(len(consultas) - 0.4, -0.6)
    for ax in ejes:
        ax.grid(False, axis="y")
        ax.grid(True, axis="x")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)


def titulo_y_leyenda(fig, titulo: str, simbolos, textos, titulo_leyenda: str | None = None) -> None:
    """Título a la izquierda y leyenda en un recuadro destacado arriba a la derecha, con el
    mismo estilo que las figuras de caminos (visualizacion.py)."""
    fig.suptitle(titulo, x=0.01, ha="left", fontsize=14, fontweight="bold")
    fig.legend(simbolos, textos, loc="outside upper right", ncol=len(textos), fontsize=12,
               title=titulo_leyenda, title_fontsize=11, facecolor="#eef3fb",
               edgecolor="#263238", framealpha=1, borderpad=0.6)


def guardar(fig, nombre: str, nota: str | None = None) -> Path:
    if nota:
        # Pie de figura: con layout="constrained" se coloca debajo de todo sin pisar nada.
        fig.supxlabel(nota, x=0.01, ha="left", fontsize=8.5, color=COLOR_TEXTO_SECUNDARIO)
    CARPETA_GRAFICAS.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA_GRAFICAS / nombre
    fig.savefig(ruta, dpi=130, bbox_inches="tight")
    plt.close(fig)
    return ruta


def filtrar(datos: pd.DataFrame, **condiciones) -> pd.DataFrame:
    mascara = pd.Series(True, index=datos.index)
    for columna, valor in condiciones.items():
        mascara &= datos[columna] == valor
    return datos[mascara]


def valor_consulta(tabla: pd.DataFrame, consulta: tuple[str, str], columna: str) -> float:
    fila = tabla[(tabla["origen"] == consulta[0]) & (tabla["destino"] == consulta[1])]
    return float(fila[columna].iloc[0])


def grafica_algoritmos_por_consulta(datos: pd.DataFrame) -> Path:
    """1. Dijkstra vs BFS vs DFS en cada consulta (criterio y pesos base)."""
    base = filtrar(datos, criterio="base", config_pesos="base")
    consultas = orden_consultas(datos)
    # (columna, título, formato del valor, límites del eje en escala log)
    metricas = [("coste_total", "Coste del camino", "{:g}", (10, 700000)),
                ("nodos_visitados", "Nodos visitados", "{:g}", (0.5, 2500)),
                ("tiempo_ms", "Tiempo (ms)", "{:.4f}", (0.00003, 0.8))]

    fig, ejes = plt.subplots(1, len(metricas), figsize=(16, 10), sharey=True, layout="constrained")
    for ax, (columna, titulo, formato, limites) in zip(ejes, metricas):
        series = {alg: [valor_consulta(filtrar(base, algoritmo=alg), c, columna) for c in consultas]
                  for alg in ORDEN_ALGORITMOS}
        extras = {}
        if columna == "coste_total":
            # En escala log casi no se aprecia cuánto más caro es BFS: se escribe al lado.
            for fila, (minimo, bfs) in enumerate(zip(series["Dijkstra"], series["BFS"])):
                if bfs > minimo:
                    extras[("BFS", fila)] = f"  (+{100 * (bfs / minimo - 1):.0f} %)"
        ax.set_xscale("log")
        ax.set_xlim(*limites)
        barras_horizontales(ax, series, COLOR_ALGORITMO, formato=formato, extras=extras)
        ax.set_title(titulo + " (escala log)", loc="left", fontsize=12, color=COLOR_TEXTO)
    preparar_filas(ejes, consultas)
    titulo_y_leyenda(fig, "Dijkstra vs BFS vs DFS en cada consulta (criterio base, pesos base)",
                     *ejes[0].get_legend_handles_labels())
    nota = ("Escala logarítmica: cada marca grande es ×10, así que conviene comparar los valores "
            "escritos y no solo el largo de las barras. (+%) = cuánto más caro es BFS que "
            "Dijkstra.\n" + NOTA_TIEMPO)
    return guardar(fig, "1_algoritmos_por_consulta.png", nota)


def grafica_panorama(resumen: pd.DataFrame) -> Path:
    """2. Los 3 algoritmos en las 6 combinaciones criterio × configuración de pesos."""
    combinaciones = [(cr, cf) for cr in ORDEN_CRITERIOS for cf in ORDEN_CONFIGS]
    etiquetas = [f"{NOMBRE_CRITERIO[cr]}\n{NOMBRE_CONFIG[cf]}" for cr, cf in combinaciones]
    n = int(resumen["consultas"].iloc[0])
    paneles = [
        ("veces_coste_minimo", f"Consultas con el camino de coste mínimo (de {n})", False, "{:.0f}"),
        ("nodos_visitados_mediana", "Nodos visitados (mediana)", False, "{:.0f}"),
        ("saltos_mediana", "Saltos del camino (mediana, escala log)", True, "{:g}"),
        ("tiempo_medio_ms", "Tiempo medio (ms)", False, "{:.3f}"),
    ]

    fig, ejes = plt.subplots(2, 2, figsize=(15, 9.5), layout="constrained")
    for ax, (columna, titulo, logaritmica, formato) in zip(ejes.flat, paneles):
        series = {}
        for alg in ORDEN_ALGORITMOS:
            series[alg] = [float(filtrar(resumen, criterio=cr, config_pesos=cf, algoritmo=alg)
                                 [columna].iloc[0]) for cr, cf in combinaciones]
        barras_agrupadas(ax, etiquetas, series, COLOR_ALGORITMO)
        # Valor encima de cada barra (también sirve si no se distinguen los colores).
        for contenedor in ax.containers:
            ax.bar_label(contenedor, labels=[formato.format(v) for v in contenedor.datavalues],
                         fontsize=8.5, color=COLOR_TEXTO, padding=2)
        if logaritmica:
            ax.set_yscale("log")
        ax.margins(y=0.15)
        ax.set_title(titulo, fontsize=11, loc="left", color=COLOR_TEXTO)
        ax.tick_params(axis="x", labelsize=8.5)
        # Separadores entre criterios (cada criterio ocupa 2 grupos).
        for x in (1.5, 3.5):
            ax.axvline(x, color="#cccccc", linewidth=1, linestyle=":")
    ejes[0, 0].set_ylim(0, n * 1.125)
    titulo_y_leyenda(fig, "Panorama: los 3 algoritmos con cada criterio y configuración de pesos "
                     f"({n} consulta{'s' if n != 1 else ''})", *ejes[0, 0].get_legend_handles_labels())
    return guardar(fig, "2_panorama.png", NOTA_TIEMPO + "  Datos: results/resumen.csv.")


def grafica_criterios_dijkstra(datos: pd.DataFrame) -> Path:
    """3. Dijkstra en cada consulta con los 3 criterios (pesos base), en barras horizontales."""
    dijkstra = filtrar(datos, config_pesos="base", algoritmo="Dijkstra")
    consultas = orden_consultas(datos)

    fig, ejes = plt.subplots(1, 2, figsize=(14, 10), sharey=True, layout="constrained",
                             width_ratios=[3, 2])
    for ax, (columna, titulo) in zip(ejes, [("coste_total", "Coste del camino"),
                                            ("longitud_saltos", "Saltos")]):
        series = {cr: [valor_consulta(filtrar(dijkstra, criterio=cr), c, columna) for c in consultas]
                  for cr in ORDEN_CRITERIOS}
        barras_horizontales(ax, series, COLOR_CRITERIO, NOMBRE_CRITERIO)
        ax.set_title(titulo, loc="left", fontsize=12, color=COLOR_TEXTO)
    ejes[1].xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    preparar_filas(ejes, consultas)
    titulo_y_leyenda(fig, "Efecto del criterio de conexión en Dijkstra (pesos base)",
                     *ejes[0].get_legend_handles_labels(), "Criterio de conexión")
    nota = ("Aristas: base 92.949 · sin generación 52.409 · solo tipos 44.964. "
            "Cada criterio tiene un subconjunto de las aristas del anterior (con los mismos\n"
            "pesos), así que el camino de Dijkstra nunca sale más barato; suele tener más saltos.")
    return guardar(fig, "3_criterios_dijkstra.png", nota)


def grafica_pesos_dijkstra(datos: pd.DataFrame) -> Path:
    """4. Dijkstra con pesos base frente a habilidades dominantes, en cada criterio.
    ★ junto al valor = el camino cambia (no solo el coste)."""
    dijkstra = filtrar(datos, algoritmo="Dijkstra")
    consultas = orden_consultas(datos)

    fig, ejes = plt.subplots(1, len(ORDEN_CRITERIOS), figsize=(16, 9), sharex=True, sharey=True,
                             layout="constrained")
    for ax, criterio in zip(ejes, ORDEN_CRITERIOS):
        del_criterio = filtrar(dijkstra, criterio=criterio)
        series = {cf: [valor_consulta(filtrar(del_criterio, config_pesos=cf), c, "coste_total")
                       for c in consultas] for cf in ORDEN_CONFIGS}
        con_hab = filtrar(del_criterio, config_pesos="habilidades_dominantes")
        cambios = {("habilidades_dominantes", fila): "  ★ otro camino"
                   for fila, c in enumerate(consultas)
                   if bool(valor_consulta(con_hab, c, "cambia_vs_pesos_base"))}
        barras_horizontales(ax, series, COLOR_CONFIG, NOMBRE_CONFIG, extras=cambios)
        ax.set_title(f"Criterio {NOMBRE_CRITERIO[criterio]}\n"
                     f"cambia el camino en {len(cambios)} de {len(consultas)}",
                     fontsize=12, loc="left", color=COLOR_TEXTO)
        ax.set_xlabel("Coste del camino")
    # Hueco a la derecha para los valores y el "★ otro camino"
    ejes[0].set_xlim(0, max(410, 1.12 * dijkstra["coste_total"].max()))
    preparar_filas(ejes, consultas)
    titulo_y_leyenda(fig, "Efecto de los pesos en Dijkstra",
                     *ejes[0].get_legend_handles_labels(), "Configuración de pesos")
    nota = ("★ = Dijkstra elige otro camino (no solo cambia el coste). Habilidades dominantes: "
            "descuento por habilidad común 40 en vez de 15.\n"
            "BFS y DFS no usan los pesos: su camino no cambia.")
    return guardar(fig, "4_pesos_dijkstra.png", nota)


def main() -> None:
    datos = anadir_comparaciones(cargar_resultados())
    resumen = calcular_resumen(datos)
    RUTA_RESUMEN.parent.mkdir(parents=True, exist_ok=True)
    resumen.to_csv(RUTA_RESUMEN, sep=";", index=False)
    print(f"✅ {RUTA_RESUMEN} ({len(resumen)} filas)\n")
    imprimir_resumen(resumen)

    print()
    for ruta in (grafica_algoritmos_por_consulta(datos),
                 grafica_panorama(resumen),
                 grafica_criterios_dijkstra(datos),
                 grafica_pesos_dijkstra(datos)):
        print(f"✅ {ruta}")


if __name__ == "__main__":
    main()
