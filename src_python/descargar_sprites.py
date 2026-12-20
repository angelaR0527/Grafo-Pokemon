"""Descarga los sprites (pixel art) de los Pokémon desde el repositorio público de PokeAPI.

Uso (desde la raíz del proyecto):
    python src_python/descargar_sprites.py

- Lee los números de Pokédex de data/processed/nodos.csv (1..801).
- Guarda cada sprite como data/sprites/{numero}.png.
- Si un sprite ya existe, no se vuelve a descargar (se puede relanzar sin repetir trabajo).
- Los sprites se suben al repositorio para que la visualización funcione sin internet.
  Este script solo hace falta para regenerarlos.

Fuente: https://github.com/PokeAPI/sprites (PokeAPI). Imágenes © Nintendo / Game Freak,
usadas con fines educativos.
"""

import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

RUTA_NODOS = Path("data/processed/nodos.csv")
CARPETA_SPRITES = Path("data/sprites")
URL_SPRITE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{numero}.png"
PAUSA_SEGUNDOS = 0.05   # pequeña pausa entre descargas para no saturar el servidor
TIMEOUT_SEGUNDOS = 15


def descargar_sprite(numero: int, destino: Path) -> bool:
    """Descarga el sprite de un número de Pokédex. Devuelve True si se guardó bien."""
    url = URL_SPRITE.format(numero=numero)
    peticion = urllib.request.Request(url, headers={"User-Agent": "grafo-pokemon-aed"})
    try:
        with urllib.request.urlopen(peticion, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            datos = respuesta.read()
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"  ❌ {numero}: {error}")
        return False

    # Un PNG válido empieza siempre por estos 8 bytes
    if not datos.startswith(b"\x89PNG\r\n\x1a\n"):
        print(f"  ❌ {numero}: la respuesta no es una imagen PNG")
        return False

    destino.write_bytes(datos)
    return True


def main() -> None:
    if not RUTA_NODOS.exists():
        print(f"❌ No se encuentra {RUTA_NODOS}. Ejecuta antes la Fase A desde la raíz del proyecto.")
        return

    nodos = pd.read_csv(RUTA_NODOS, sep=";", keep_default_na=False)
    numeros = sorted(nodos["pokedex_number"].astype(int).unique())
    CARPETA_SPRITES.mkdir(parents=True, exist_ok=True)

    descargados, ya_estaban, fallidos = 0, 0, []
    print(f"Descargando sprites de {len(numeros)} Pokémon en {CARPETA_SPRITES}/ ...")

    for numero in numeros:
        destino = CARPETA_SPRITES / f"{numero}.png"
        if destino.exists():
            ya_estaban += 1
            continue
        if descargar_sprite(numero, destino):
            descargados += 1
        else:
            fallidos.append(numero)
        time.sleep(PAUSA_SEGUNDOS)

    print(f"✅ Descargados: {descargados} · Ya estaban: {ya_estaban} · Fallidos: {len(fallidos)}")
    if fallidos:
        print(f"   Fallidos (se dibujarán como círculo): {fallidos}")
        print("   Puedes relanzar el script para reintentarlos.")


if __name__ == "__main__":
    main()
