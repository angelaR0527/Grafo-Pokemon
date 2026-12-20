"""Fase C: página HTML interactiva de cada consulta.

Uso (desde la raíz del proyecto, después de `make run` o de una consulta suelta):
    python src_python/interactivo.py                       # todas las consultas
    python src_python/interactivo.py "pikachu" "mewtwo"    # solo una consulta

Lee los mismos ficheros que visualizacion.py y genera:
    results/interactivo/{origen}_{destino}.html

Cada página se abre con doble clic en cualquier navegador, sin conexión: los datos y los
sprites van dentro del propio fichero. Tiene desplegables para elegir algoritmo, criterio de
conexión y pesos; los nodos se arrastran y al pasar el ratón se ven los datos.

Python solo prepara los datos (en JSON) y los inserta en la plantilla
src_python/plantilla_interactivo.html, que es la que dibuja. Los caminos y los costes son los
que ha calculado C++: aquí no se busca ningún camino.
"""

import base64
import json
import sys
from pathlib import Path

import matplotlib.image as mpimg
import numpy as np
import pandas as pd
from matplotlib.colors import to_hex

import visualizacion as vis
from graficas_comparativas import COLOR_ALGORITMO

PLANTILLA = Path(__file__).with_name("plantilla_interactivo.html")
CARPETA_INTERACTIVO = Path("results/interactivo")
MARCA_DATOS = "/*DATOS*/null"  # se sustituye por el JSON de la consulta


def datos_sprite(numero: int) -> dict | None:
    """Sprite en base64 y, para centrarlo en el círculo, el centro y el radio (en píxeles)
    de su parte visible. None si no existe el fichero."""
    ruta = vis.CARPETA_SPRITES / f"{numero}.png"
    if not ruta.exists():
        return None
    filas, columnas = np.nonzero(mpimg.imread(ruta)[..., 3] > 0.05)
    # +0.5: centro del píxel
    y, x = (filas.min() + filas.max()) / 2, (columnas.min() + columnas.max()) / 2
    radio = float(np.hypot(filas - y, columnas - x).max())
    return {"png": base64.b64encode(ruta.read_bytes()).decode("ascii"),
            "x": float(x) + 0.5, "y": float(y) + 0.5, "radio": round(radio, 1)}


def datos_consulta(filas: pd.DataFrame, origen: str, destino: str, nodos: pd.DataFrame) -> dict:
    """Todo lo que necesita la página: los caminos de cada combinación y los Pokémon que
    aparecen en ellos. En los caminos, cada Pokémon es su posición en la lista 'pokemon',
    para no repetir nombres (DFS tiene caminos de cientos de nodos)."""
    posicion = {origen: 0}
    posicion.setdefault(destino, len(posicion))
    caminos = {}
    for fila in filas.itertuples():
        existe = str(fila.existe_camino).lower() == "true"
        camino = vis.separar(fila.camino) if existe else []
        caminos[f"{fila.algoritmo}|{fila.criterio}|{fila.config_pesos}"] = {
            "nodos": [posicion.setdefault(nombre, len(posicion)) for nombre in camino],
            "pesos": [float(p) for p in vis.separar(fila.pesos_tramos)] if existe else [],
            "coste": float(fila.coste_total) if existe else None,
            "visitados": int(fila.nodos_visitados),
            "tiempo": float(fila.tiempo_ms),
        }

    pokemon = []
    for nombre in posicion:
        p = nodos.loc[nombre]
        pokemon.append({
            "nombre": vis.nombre_visible(nombre),
            "numero": int(p["pokedex_number"]),
            "tipos": [t for t in (p["tipo1"], p["tipo2"]) if t],
            "generacion": int(p["generacion"]),
            "habilidades": vis.separar(p["habilidades"]),
            "sprite": datos_sprite(int(p["pokedex_number"])),
        })

    return {
        "origen": posicion[origen], "destino": posicion[destino], "caminos": caminos, "pokemon": pokemon,
        # Constantes compartidas con las figuras, para que el estilo y la afinidad coincidan
        "pesoMax": vis.PESO_MAX, "pesoMin": vis.PESO_MIN,
        "colorOrigen": vis.COLOR_ORIGEN, "colorIntermedio": vis.COLOR_INTERMEDIO,
        "colorDestino": vis.COLOR_DESTINO,
        "colorAlgoritmo": COLOR_ALGORITMO,
        "coloresAfinidad": [to_hex(vis.MAPA_AFINIDAD(i / 100)) for i in range(101)],
        "diametro": vis.DIAMETRO_NODO, "zoomSprite": vis.ZOOM_SPRITE,
        "radioUtil": vis.RADIO_UTIL, "maxNodos": vis.MAX_NODOS_DIBUJO,
        "nodosInicio": vis.NODOS_INICIO, "nodosFinal": vis.NODOS_FINAL,
    }


def crear_pagina(resultados: pd.DataFrame, nodos: pd.DataFrame, origen: str, destino: str) -> Path:
    datos = datos_consulta(vis.filas_consulta(resultados, origen, destino), origen, destino, nodos)
    # "<\/" evita que un texto con "</script>" cierre el script de la página
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pagina = PLANTILLA.read_text(encoding="utf-8").replace(MARCA_DATOS, texto)
    CARPETA_INTERACTIVO.mkdir(parents=True, exist_ok=True)
    ruta = CARPETA_INTERACTIVO / f"{vis.nombre_fichero(origen)}_{vis.nombre_fichero(destino)}.html"
    ruta.write_text(pagina, encoding="utf-8")
    return ruta


def main() -> None:
    resultados, _ = vis.cargar_datos()
    nodos = pd.read_csv(vis.RUTA_NODOS, sep=";", keep_default_na=False).set_index("nombre")
    consultas = vis.consultas_pedidas(resultados, "interactivo.py")

    print(f"Generando {len(consultas)} página(s) en {CARPETA_INTERACTIVO}/ ...")
    for origen, destino in consultas:
        print(f"  ✅ {crear_pagina(resultados, nodos, origen, destino)}")


if __name__ == "__main__":
    main()
