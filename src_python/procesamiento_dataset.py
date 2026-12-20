import ast
from pathlib import Path
import pandas as pd

RUTA_RAW = Path("data/raw/pokemon.csv")
RUTA_SALIDA = Path("data/processed/nodos.csv")

def limpiar_texto(valor) -> str:
    if valor is None or pd.isna(valor):
        return ""
    texto = str(valor).strip().lower()
    if texto in {"", "nan", "none", "null"}:
        return ""
    return " ".join(texto.split())

def limpiar_habilidades(valor) -> str:
    if valor is None or pd.isna(valor):
        return ""
    texto = str(valor).strip()
    if not texto or texto.lower() in {"nan", "none", "null"}:
        return ""
    
    elementos = []
    if texto.startswith("[") and texto.endswith("]"):
        try:
            parsed = ast.literal_eval(texto)
            if isinstance(parsed, (list, tuple, set)):
                elementos = list(parsed)
        except (ValueError, SyntaxError):
            elementos = []
            
    if not elementos:
        separador = "|" if "|" in texto and "," not in texto else ","
        elementos = texto.split(separador)
        
    limpias = []
    for item in elementos:
        limpia = " ".join(str(item).strip(" []'\"“”").lower().split())
        if limpia and limpia not in {"nan", "none", "null"} and limpia not in limpias:
            limpias.append(limpia)
            
    return "|".join(limpias)

def procesar_dataset():
    if not RUTA_RAW.exists():
        print(f"❌ Error: No se encuentra el archivo original en {RUTA_RAW}")
        return

    df = pd.read_csv(RUTA_RAW, sep=",", encoding="utf-8")
    
    columnas_requeridas = ["pokedex_number", "name", "type1", "type2", "generation", "abilities"]
    faltantes = [col for col in columnas_requeridas if col not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en {RUTA_RAW}: {faltantes}")

    procesado = pd.DataFrame({
        "pokedex_number": pd.to_numeric(df["pokedex_number"], errors="coerce"),
        "nombre": df["name"].apply(limpiar_texto),
        "tipo1": df["type1"].apply(limpiar_texto),
        "tipo2": df["type2"].apply(limpiar_texto),
        "generacion": pd.to_numeric(df["generation"], errors="coerce"),
        "habilidades": df["abilities"].apply(limpiar_habilidades)
    })

    # En 7 Pokémon con formas alternativas (Alola, etc.) el dataset
    # original repite el tipo1 en type2 (p. ej. raichu: electric/electric). Un Pokémon con el
    # mismo tipo en los dos huecos es en realidad monotipo, así que se deja tipo2 vacío.
    mismo_tipo = procesado["tipo2"] == procesado["tipo1"]
    procesado.loc[mismo_tipo, "tipo2"] = ""

    procesado = procesado[
        (procesado["nombre"] != "") &
        (procesado["generacion"].notna()) &
        (procesado["pokedex_number"].notna())
    ].copy()

    procesado["generacion"] = procesado["generacion"].astype(int)
    procesado["pokedex_number"] = procesado["pokedex_number"].astype(int)

    procesado = procesado.drop_duplicates(subset=["nombre"], keep="first").reset_index(drop=True)

    columnas_finales = ["pokedex_number", "nombre", "tipo1", "tipo2", "generacion", "habilidades"]
    procesado = procesado[columnas_finales]

    RUTA_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    procesado.to_csv(RUTA_SALIDA, sep=";", index=False, encoding="utf-8")

    print(f"✅ Preprocesamiento completado. Se han generado {len(procesado)} nodos.")
    print(f"📁 Archivo guardado en: {RUTA_SALIDA}\n")
    print("Muestra de las primeras 5 filas:")
    print(procesado.head(5))

if __name__ == "__main__":
    procesar_dataset()