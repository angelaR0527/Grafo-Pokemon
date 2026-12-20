"""Fase C: visualización de los resultados de la Fase B (C++).

Uso (desde la raíz del proyecto, después de `make run`):
    python src_python/visualizacion.py                       # todas las consultas
    python src_python/visualizacion.py "pikachu" "mewtwo"    # solo una consulta

Lee:
    data/processed/nodos.csv   -> nombre -> número de Pokédex (para el sprite)
    results/resultado.csv      -> caminos, costes y pesos de cada tramo (salida de C++)
    data/sprites/{num}.png     -> sprites pixel art (src_python/descargar_sprites.py)

Genera en results/figuras/:
    {origen}_{destino}_criterios.png  -> camino de Dijkstra en los 3 criterios (pesos base)
    {origen}_{destino}_algoritmos.png -> Dijkstra vs BFS vs DFS (criterio y pesos base);
                                         los caminos largos de DFS se dibujan abreviados

La lógica de grafos (caminos, costes) está toda en C++; aquí solo se dibuja lo que C++
ha calculado. Sprites © Nintendo / Game Freak, vía PokeAPI, con fines educativos.
"""

import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja a fichero, sin abrir ventanas (funciona en cualquier equipo)

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
from matplotlib.patches import FancyBboxPatch

RUTA_NODOS = Path("data/processed/nodos.csv")
RUTA_RESULTADOS = Path("results/resultado.csv")
CARPETA_SPRITES = Path("data/sprites")
CARPETA_FIGURAS = Path("results/figuras")

# Afinidad: convierte el peso de una arista en un porcentaje de parecido.
#   peso máximo = peso_base + pen_no_mismo_tipo1 + pen_no_tipo2_o_monotipo
#                 + pen_distinta_generacion = 100 + 40 + 20 + 10 = 170 (nada en común)
#   peso mínimo = peso_minimo = 1
# Es igual en las dos configuraciones de pesos (el descuento por habilidades no cambia
# el peor caso). Debe coincidir con PesosRegla en src_cpp/GrafoPokemon.hpp.
PESO_MAX = 170.0
PESO_MIN = 1.0

CRITERIOS = ["base", "sin_generacion", "solo_tipos"]
NOMBRE_CRITERIO = {
    "base": "Criterio base (tipo, habilidad o generación)",
    "sin_generacion": "Sin generación (tipo o habilidad)",
    "solo_tipos": "Solo tipos",
}

COLOR_ORIGEN = "#2e7d32"      # verde
COLOR_INTERMEDIO = "#1565c0"  # azul
COLOR_DESTINO = "#c62828"     # rojo
MAPA_AFINIDAD = plt.get_cmap("RdYlGn")  # rojo = poco parecidos, verde = muy parecidos

CREDITO = "Sprites: PokeAPI, © Nintendo / Game Freak."
ANCHO_MINIMO = 10.5  # pulgadas: para que quepan el título y la leyenda aunque el camino sea corto

# Nodos: círculo blanco con borde de color y el sprite dentro (medidas en puntos)
DIAMETRO_NODO = 104
GROSOR_NODO = 4
ZOOM_SPRITE = 0.85
RADIO_UTIL = DIAMETRO_NODO / 2 - 5  # radio libre para el sprite, sin tocar el borde

# Cabecera de la figura (pulgadas): título a la izquierda y leyenda a la derecha. Tiene su
# propia franja para que la leyenda nunca tape un camino.
ALTO_CABECERA = 1.75
ALTO_FILA = 2.6
ALTO_PIE = 0.3
ANCHO_LEYENDA = 4.7
ALTO_LEYENDA = 1.45
FONDO_LEYENDA = "#eef3fb"
BORDE_LEYENDA = "#263238"

# Caminos largos (DFS): se dibujan los NODOS_INICIO primeros, una caja '···' y los
# NODOS_FINAL últimos. En el CSV el camino siempre está completo.
MAX_NODOS_DIBUJO = 6
NODOS_INICIO = 3
NODOS_FINAL = 2

ALGORITMOS = ["Dijkstra", "BFS", "DFS"]
DESCRIPCION_ALGORITMO = {
    "Dijkstra": "Dijkstra (camino de menor coste)",
    "BFS": "BFS (camino de menos saltos)",
    "DFS": "DFS (primer camino en profundidad)",
}


# ---------------------------------------------------------------- datos

def afinidad(peso: float) -> float:
    """Porcentaje de afinidad de una arista: 100 % = peso mínimo, 0 % = peso máximo."""
    return 100.0 * (PESO_MAX - peso) / (PESO_MAX - PESO_MIN)


def cargar_datos() -> tuple[pd.DataFrame, dict[str, int]]:
    """Carga resultado.csv y el diccionario nombre -> número de Pokédex."""
    for ruta in (RUTA_NODOS, RUTA_RESULTADOS):
        if not ruta.exists():
            sys.exit(f"❌ No se encuentra {ruta}. Ejecuta antes la Fase A y `make run` "
                     "desde la raíz del proyecto.")

    nodos = pd.read_csv(RUTA_NODOS, sep=";", keep_default_na=False)
    numero_pokedex = dict(zip(nodos["nombre"], nodos["pokedex_number"].astype(int)))

    # keep_default_na=False: un camino o unos pesos vacíos se leen como "" y no como NaN
    resultados = pd.read_csv(RUTA_RESULTADOS, sep=";", keep_default_na=False)
    return resultados, numero_pokedex


def separar(texto: str) -> list[str]:
    """'a|b|c' -> ['a', 'b', 'c']; '' -> []."""
    texto = str(texto)
    return texto.split("|") if texto else []


def nombre_fichero(texto: str) -> str:
    """Nombre seguro para un fichero: 'mr. mime' -> 'mr_mime'."""
    return re.sub(r"[^a-z0-9]+", "_", texto.lower()).strip("_")


def nombre_visible(nombre: str) -> str:
    """Nombre para mostrar, con mayúsculas: 'mr. mime' -> 'Mr. Mime', 'ho-oh' -> 'Ho-Oh'.
    En los CSV y en C++ los nombres siguen en minúsculas. No se usa str.title() porque
    escribiría "Farfetch'D"."""
    visible = re.sub(r"(^|[\s-])(\w)", lambda m: m[1] + m[2].upper(), nombre)
    # Jangmo-o, Hakamo-o y Kommo-o se escriben así oficialmente, con la última en minúscula
    return re.sub(r"mo-O$", "mo-o", visible)


# ---------------------------------------------------------------- dibujo

def cargar_sprite(nombre: str, numero_pokedex: dict[str, int]):
    """Devuelve la imagen del sprite o None si no existe (se dibujará un círculo)."""
    numero = numero_pokedex.get(nombre)
    ruta = CARPETA_SPRITES / f"{numero}.png"
    if numero is None or not ruta.exists():
        return None
    return mpimg.imread(ruta)


def ajustar_sprite(sprite) -> tuple:
    """Recorta los márgenes transparentes para que el Pokémon quede centrado en el círculo
    y calcula el zoom: el normal o, si no cabe, el mayor que no se sale del borde."""
    filas, columnas = np.nonzero(sprite[..., 3] > 0.05)  # canal alfa: píxeles visibles
    recorte = sprite[filas.min():filas.max() + 1, columnas.min():columnas.max() + 1]
    centro_fila = (filas.min() + filas.max()) / 2
    centro_columna = (columnas.min() + columnas.max()) / 2
    radio = np.hypot(filas - centro_fila, columnas - centro_columna).max()
    return recorte, min(ZOOM_SPRITE, RADIO_UTIL / radio)


def abreviar(camino: list[str], pesos: list[float]) -> tuple[list[str], list]:
    """Si el camino es muy largo (DFS puede tener cientos de nodos), se dibujan los
    primeros y los últimos con una caja '···' en medio. Devuelve los nodos a dibujar y,
    para cada tramo dibujado, su peso (o None si el tramo toca la caja '···')."""
    if len(camino) <= MAX_NODOS_DIBUJO:
        return camino, list(pesos)
    ocultos = len(camino) - (NODOS_INICIO + NODOS_FINAL)
    elipsis = f"··· {ocultos} Pokémon más ···"
    nodos = camino[:NODOS_INICIO] + [elipsis] + camino[-NODOS_FINAL:]
    tramos = (list(pesos[:NODOS_INICIO - 1]) + [None, None]
              + list(pesos[-(NODOS_FINAL - 1):] if NODOS_FINAL > 1 else []))
    return nodos, tramos


def dibujar_camino(ax, camino: list[str], pesos: list[float], titulo: str,
                   numero_pokedex: dict[str, int], max_nodos: int) -> None:
    """Dibuja un camino en horizontal: sprites en los nodos y % de afinidad en las aristas."""
    ax.set_title(titulo, loc="left", fontsize=11, fontweight="bold")
    ax.set_xlim(-0.6, max(max_nodos, 2) - 0.4)
    ax.set_ylim(-0.75, 0.6)
    ax.axis("off")

    if not camino:
        ax.text(0.5, 0.5, "⚠ No existe camino entre estos Pokémon con este criterio",
                transform=ax.transAxes, ha="center", va="center", fontsize=12,
                color=COLOR_DESTINO)
        return

    nodos, tramos = abreviar(camino, pesos)
    elipsis = nodos[NODOS_INICIO] if len(nodos) < len(camino) else None

    # Grafo de NetworkX con solo los nodos y aristas que se dibujan
    G = nx.Graph()
    G.add_nodes_from(nodos)
    for (u, v), peso in zip(zip(nodos, nodos[1:]), tramos):
        if peso is None:
            G.add_edge(u, v, abreviado=True)
        else:
            G.add_edge(u, v, abreviado=False, peso=peso, afinidad=afinidad(peso))
    posiciones = {nombre: (i, 0.0) for i, nombre in enumerate(nodos)}

    # Tramos que tocan la caja '···': línea gris discontinua, sin afinidad
    abreviadas = [(u, v) for u, v, d in G.edges(data=True) if d["abreviado"]]
    if abreviadas:
        nx.draw_networkx_edges(G, posiciones, ax=ax, edgelist=abreviadas, edge_color="0.55",
                               width=3, style="dashed")
        ax.text(*posiciones[elipsis], elipsis, ha="center", va="center", fontsize=10,
                color="0.25", bbox=dict(boxstyle="round,pad=0.6", fc="0.92", ec="0.55"))

    # Aristas: color y grosor según la afinidad, con la etiqueta en %
    aristas = [(u, v, d) for u, v, d in G.edges(data=True) if not d["abreviado"]]
    if aristas:
        colores = [MAPA_AFINIDAD(d["afinidad"] / 100.0) for _, _, d in aristas]
        lista = [(u, v) for u, v, _ in aristas]
        # Línea gris debajo a modo de borde: sin ella, los tonos amarillos (~50 %) apenas
        # se ven sobre el fondo blanco.
        nx.draw_networkx_edges(G, posiciones, ax=ax, edgelist=lista, edge_color="0.35", width=9)
        nx.draw_networkx_edges(G, posiciones, ax=ax, edgelist=lista, edge_color=colores, width=6)
        etiquetas = {(u, v): f"{d['afinidad']:.0f} %\n(peso {d['peso']:g})"
                     for u, v, d in aristas}
        # Etiquetas por encima de la arista, para que no tapen su color
        encima = {nombre: (x, y + 0.17) for nombre, (x, y) in posiciones.items()}
        nx.draw_networkx_edge_labels(G, encima, edge_labels=etiquetas, ax=ax,
                                     font_size=9, rotate=False,
                                     bbox=dict(boxstyle="round,pad=0.25", fc="white",
                                               ec="0.7", alpha=0.95))

    # Nodos: sprite dentro de un círculo de color (relleno si falta el sprite) y nombre debajo
    for i, nombre in enumerate(nodos):
        if nombre == elipsis:
            continue  # la caja '···' ya está dibujada
        if len(nodos) == 1:
            color, rol = COLOR_ORIGEN, "origen = destino"
        elif i == 0:
            color, rol = COLOR_ORIGEN, "origen"
        elif i == len(nodos) - 1:
            color, rol = COLOR_DESTINO, "destino"
        else:
            color, rol = COLOR_INTERMEDIO, ""

        sprite = cargar_sprite(nombre, numero_pokedex)
        nx.draw_networkx_nodes(G, posiciones, nodelist=[nombre], ax=ax,
                               node_size=DIAMETRO_NODO ** 2, edgecolors=color,
                               linewidths=GROSOR_NODO,
                               node_color="white" if sprite is not None else color)
        if sprite is not None:
            recorte, zoom = ajustar_sprite(sprite)
            # interpolation="nearest": al ampliar, el pixel art se ve nítido (no borroso)
            imagen = OffsetImage(recorte, zoom=zoom, interpolation="nearest")
            ax.add_artist(AnnotationBbox(imagen, posiciones[nombre], frameon=False, pad=0))

        texto = nombre_visible(nombre) + (f"\n({rol})" if rol else "")
        ax.text(i, -0.52, texto, ha="center", va="top", fontsize=10,
                color=color, fontweight="bold")


def info_fila(fila: pd.Series, con_visitados: bool = False) -> str:
    """Resumen de una fila del CSV para el título: coste, saltos, afinidad media y,
    opcionalmente, nodos visitados. La afinidad media usa el camino completo."""
    if str(fila["existe_camino"]).lower() != "true":
        return "sin camino"
    pesos = [float(p) for p in separar(fila["pesos_tramos"])]
    saltos = int(fila["longitud_saltos"])
    texto = f"coste {float(fila['coste_total']):g} · {saltos} salto{'s' if saltos != 1 else ''}"
    if pesos:  # sin tramos (origen = destino) la afinidad media no tiene sentido
        media = sum(afinidad(p) for p in pesos) / len(pesos)
        texto += f" · afinidad media {media:.0f} %"
    if con_visitados:
        visitados = int(fila["nodos_visitados"])
        texto += f" · {visitados} nodo{'s' if visitados != 1 else ''} visitado{'s' if visitados != 1 else ''}"
    return texto


def nodos_dibujados(camino: list[str]) -> int:
    """Nº de posiciones que ocupa un camino en el dibujo (los largos se abrevian)."""
    return min(len(camino), MAX_NODOS_DIBUJO)


def dibujar_leyenda(fig, hay_abreviados: bool) -> None:
    """Recuadro con la leyenda en la esquina superior derecha: colores de los nodos, escala
    de afinidad de las aristas y, si la figura lo usa, el tramo abreviado."""
    ancho, alto = fig.get_size_inches()
    margen = 0.15
    ax = fig.add_axes([(ancho - ANCHO_LEYENDA - margen) / ancho,
                       (alto - ALTO_LEYENDA - margen) / alto,
                       ANCHO_LEYENDA / ancho, ALTO_LEYENDA / alto])
    # Coordenadas en pulgadas: facilita colocar cada elemento
    ax.set_xlim(0, ANCHO_LEYENDA)
    ax.set_ylim(0, ALTO_LEYENDA)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.05, 0.05), ANCHO_LEYENDA - 0.1, ALTO_LEYENDA - 0.1,
                                boxstyle="round,pad=0,rounding_size=0.1",
                                fc=FONDO_LEYENDA, ec=BORDE_LEYENDA, lw=2))

    # Nodos
    for x, color, texto in [(0.3, COLOR_ORIGEN, "Origen"), (1.5, COLOR_INTERMEDIO, "Intermedio"),
                            (3.1, COLOR_DESTINO, "Destino")]:
        ax.scatter([x], [1.17], s=170, facecolor="white", edgecolor=color, linewidth=3)
        ax.text(x + 0.18, 1.16, texto, fontsize=11.5, fontweight="bold", color=color, va="center")

    # Aristas: escala de color de la afinidad
    ax.text(0.2, 0.8, "Afinidad", fontsize=11.5, fontweight="bold", va="center")
    ax.text(1.12, 0.8, "0 %", fontsize=10.5, va="center")
    ax.imshow([[i / 100 for i in range(101)]], cmap=MAPA_AFINIDAD, aspect="auto",
              extent=(1.5, 3.85, 0.71, 0.89), zorder=2)
    ax.plot([1.5, 3.85, 3.85, 1.5, 1.5], [0.71, 0.71, 0.89, 0.89, 0.71], color="0.35", lw=1)
    ax.text(3.92, 0.8, "100 %", fontsize=10.5, va="center")
    ax.text(1.5, 0.56, "poco parecidos", fontsize=9.5, va="center")
    ax.text(3.85, 0.56, "muy parecidos", fontsize=9.5, va="center", ha="right")

    # Última línea: fórmula y, si hace falta, el tramo abreviado
    ax.text(0.2, 0.27, "afinidad = 100·(170 − peso) / 169", fontsize=10, va="center")
    if hay_abreviados:
        ax.plot([2.85, 3.25], [0.27, 0.27], color="0.45", lw=3, linestyle="--")
        ax.text(3.32, 0.27, "tramo abreviado", fontsize=10, va="center")
    ax.set_xlim(0, ANCHO_LEYENDA)  # imshow cambia los límites: se restauran
    ax.set_ylim(0, ALTO_LEYENDA)


def figura_de_filas(titulo: str, subtitulo: str, detalle: str, paneles: list[tuple[str, pd.Series | None]],
                    con_visitados: bool, numero_pokedex: dict[str, int], ruta: Path) -> Path:
    """Dibuja una figura con un camino por fila y la guarda. 'paneles' es una lista de
    (nombre del panel, fila del CSV o None si no hay datos)."""
    caminos = [separar(f["camino"]) if f is not None else [] for _, f in paneles]
    max_nodos = max([nodos_dibujados(c) for c in caminos] + [2])

    ancho = max(ANCHO_MINIMO, 2.6 * max_nodos)
    alto = ALTO_CABECERA + ALTO_FILA * len(paneles) + ALTO_PIE
    fig, ejes = plt.subplots(len(paneles), 1, figsize=(ancho, alto))
    for y, texto, tamano, grosor in [(0.2, titulo, 18, "bold"), (0.62, subtitulo, 15, "bold"),
                                     (0.98, detalle, 12, "normal")]:
        fig.text(0.2 / ancho, 1 - y / alto, texto, fontsize=tamano, fontweight=grosor,
                 ha="left", va="top")

    for ax, (nombre_panel, fila), camino in zip(ejes, paneles, caminos):
        if fila is None:
            dibujar_camino(ax, [], [], nombre_panel, numero_pokedex, max_nodos)
            continue
        pesos = [float(p) for p in separar(fila["pesos_tramos"])]
        titulo_panel = f"{nombre_panel}  —  {info_fila(fila, con_visitados)}"
        dibujar_camino(ax, camino, pesos, titulo_panel, numero_pokedex, max_nodos)

    fig.text(0.2 / ancho, 0.08 / alto, CREDITO, fontsize=9, color="0.3", ha="left", va="bottom")
    fig.tight_layout(rect=(0, ALTO_PIE / alto, 1, 1 - ALTO_CABECERA / alto))
    dibujar_leyenda(fig, any(len(c) > MAX_NODOS_DIBUJO for c in caminos))
    CARPETA_FIGURAS.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=110)
    plt.close(fig)
    return ruta


def filas_consulta(resultados: pd.DataFrame, origen: str, destino: str) -> pd.DataFrame:
    return resultados[(resultados["origen"] == origen) & (resultados["destino"] == destino)]


def figura_por_criterio(resultados: pd.DataFrame, origen: str, destino: str,
                        numero_pokedex: dict[str, int]) -> Path:
    """Imagen 1: camino de Dijkstra (pesos base) en cada criterio de conexión."""
    filas = filas_consulta(resultados, origen, destino)
    filas = filas[(filas["algoritmo"] == "Dijkstra") & (filas["config_pesos"] == "base")]
    filas = filas.set_index("criterio")
    paneles = [(NOMBRE_CRITERIO[c], filas.loc[c] if c in filas.index else None)
               for c in CRITERIOS]
    ruta = CARPETA_FIGURAS / f"{nombre_fichero(origen)}_{nombre_fichero(destino)}_criterios.png"
    return figura_de_filas("Camino de Dijkstra", f"{nombre_visible(origen)} → {nombre_visible(destino)}",
                           "3 criterios de conexión, pesos base", paneles, False, numero_pokedex, ruta)


def figura_por_algoritmo(resultados: pd.DataFrame, origen: str, destino: str,
                         numero_pokedex: dict[str, int]) -> Path:
    """Imagen 2: camino de Dijkstra, BFS y DFS (criterio base, pesos base)."""
    filas = filas_consulta(resultados, origen, destino)
    filas = filas[(filas["criterio"] == "base") & (filas["config_pesos"] == "base")]
    filas = filas.set_index("algoritmo")
    paneles = [(DESCRIPCION_ALGORITMO[a], filas.loc[a] if a in filas.index else None)
               for a in ALGORITMOS]
    ruta = CARPETA_FIGURAS / f"{nombre_fichero(origen)}_{nombre_fichero(destino)}_algoritmos.png"
    return figura_de_filas("Dijkstra vs BFS vs DFS", f"{nombre_visible(origen)} → {nombre_visible(destino)}",
                           "criterio base, pesos base", paneles, True, numero_pokedex, ruta)


# ---------------------------------------------------------------- programa

def consultas_pedidas(resultados: pd.DataFrame, script: str) -> list[tuple[str, str]]:
    """Consultas a dibujar: todas las del CSV o, si se pasan dos nombres, solo esa.
    La usa también interactivo.py ('script' es el nombre que sale en la ayuda)."""
    consultas = list(dict.fromkeys(zip(resultados["origen"], resultados["destino"])))
    if len(sys.argv) == 3:
        pedida = (sys.argv[1].strip().lower(), sys.argv[2].strip().lower())
        if pedida not in consultas:
            sys.exit(f"⚠️  La consulta {pedida[0]} -> {pedida[1]} no está en {RUTA_RESULTADOS}.\n"
                     "    Añádela a entrada.txt y ejecuta `make run`, o ejecuta antes "
                     f"./grafo_pokemon \"{pedida[0]}\" \"{pedida[1]}\".")
        return [pedida]
    if len(sys.argv) != 1:
        sys.exit(f'📖 Uso: python src_python/{script} ["pokemon1" "pokemon2"]')
    return consultas


def main() -> None:
    resultados, numero_pokedex = cargar_datos()
    consultas = consultas_pedidas(resultados, "visualizacion.py")

    print(f"Generando figuras de {len(consultas)} consulta(s) en {CARPETA_FIGURAS}/ ...")
    for origen, destino in consultas:
        for crear_figura in (figura_por_criterio, figura_por_algoritmo):
            ruta = crear_figura(resultados, origen, destino, numero_pokedex)
            print(f"  ✅ {ruta}")


if __name__ == "__main__":
    main()
