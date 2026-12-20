# Grafo de Pokémon: caminos con Dijkstra, BFS y DFS

Actividad del Tema 4 (Grafos) de **Algoritmos y Estructuras de Datos I**, curso 26/27.
Autoras: **Lisbeth Asanza Sánchez** y **Ángela Rogel González**.

Modelamos los 801 Pokémon de las generaciones 1–7 como un **grafo ponderado y no
dirigido**, en el que dos Pokémon están unidos si se parecen y el peso de la arista es
menor cuanto más se parecen. Dados un Pokémon origen y uno destino, buscamos el camino
entre ellos con **Dijkstra** (el algoritmo principal, que usa los pesos) y lo comparamos
con **BFS** y **DFS** en coste, número de saltos, nodos visitados y tiempo. Repetimos el
experimento con **3 criterios de conexión** y **2 configuraciones de pesos**.

El núcleo (grafo y algoritmos) está en **C++17**. Python se usa solo para preprocesar
los datos (Fase A) y para visualizar y analizar los resultados (Fase C).

![Dijkstra vs BFS vs DFS: bulbasaur → piplup](results/figuras/bulbasaur_piplup_algoritmos.png)

---

## Requisitos

- Linux (probado en Ubuntu) con **g++ compatible con C++17** y **make** (probado con
  g++ 15.2 y GNU Make 4.4).
- **Python ≥ 3.12** con `venv` (probado con Python 3.14). Las librerías, con versión
  exacta, están en [`requirements.txt`](requirements.txt): pandas, numpy, matplotlib y
  networkx.
- No hace falta conexión a internet: el dataset y los sprites ya están en el repositorio.

## Ejecución desde cero

Los resultados de la entrega **ya están generados** en [`results/`](results/): se pueden
consultar sin ejecutar nada. Para reproducirlos, lanza estos comandos **desde la raíz del
repositorio**:

```bash
# 0. Entorno de Python (solo la primera vez)
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 1. Fase A: preprocesado (data/raw/pokemon.csv -> data/processed/nodos.csv)
python src_python/procesamiento_dataset.py

# 2. Fase B: compilar y ejecutar las 16 consultas de ejemplo de entrada.txt
make
make run                    # = ./grafo_pokemon entrada.txt; escribe results/resultado.csv

# 3. Fase C: figuras de los caminos, tabla resumen, gráficas comparativas y páginas interactivas
python src_python/visualizacion.py           # results/figuras/*.png (32 imágenes)
python src_python/graficas_comparativas.py   # results/resumen.csv y results/figuras/graficas/
python src_python/interactivo.py             # results/interactivo/*.html (16 páginas)
```

El proceso completo tarda menos de un minuto.

## Uso del programa

Todo se lanza desde la raíz del repositorio, con el programa compilado (`make`) y el entorno
de Python activado (`source venv/bin/activate`). Primero se hace la consulta y después se
generan las salidas que se quieran:

| Qué quieres | Comando | Resultado |
|---|---|---|
| [1. Buscar caminos](#1-buscar-caminos) | `./grafo_pokemon "pikachu" "mewtwo"` | Tablas en consola y `results/resultado.csv` |
| [2. Ejecutar las 16 consultas de ejemplo](#2-consultas-de-ejemplo-entradatxt) | `make run` | Lo mismo, con las consultas de `entrada.txt` |
| [3. Figuras de los caminos](#3-figuras-de-los-caminos) | `python src_python/visualizacion.py` | 2 imágenes por consulta en `results/figuras/` |
| [4. Gráficas comparativas](#4-gráficas-comparativas) | `python src_python/graficas_comparativas.py` | 4 gráficas en `results/figuras/graficas/` y `results/resumen.csv` |
| [5. Páginas interactivas](#5-páginas-interactivas) | `python src_python/interactivo.py` | 1 página HTML por consulta en `results/interactivo/` |

> Los pasos 3, 4 y 5 dibujan lo que haya en `results/resultado.csv`, y **cada ejecución de
> `./grafo_pokemon` lo sobrescribe**. Para volver a los resultados de la entrega, ejecuta
> `make run` y después los scripts de los pasos 3, 4 y 5.

**Ejemplo completo** con una consulta propia:

```bash
./grafo_pokemon "charmander" "mewtwo"                       # calcula los caminos (C++)
python src_python/visualizacion.py "charmander" "mewtwo"    # imágenes
python src_python/interactivo.py "charmander" "mewtwo"      # página interactiva
xdg-open results/interactivo/charmander_mewtwo.html         # la abre en el navegador
```

### 1. Buscar caminos

Sin argumentos, el programa muestra la ayuda:

```text
$ ./grafo_pokemon
📖 Uso:

1. Buscar caminos (guarda el resultado en results/resultado.csv)

  Comparación entre dos Pokémon:      ./grafo_pokemon "pokemon1" "pokemon2"
  Comparación cargada por fichero:    ./grafo_pokemon entrada.txt

  · Pon cada nombre entre comillas (algunos tienen espacios: "mr. mime").
  · El fichero lleva una consulta por línea con el formato origen;destino.
  · entrada.txt ya trae 16 consultas de ejemplo.
  · Cada ejecución sobrescribe el resultado anterior.

2. Ver los resultados (después del paso 1)

  Figuras de los caminos:             python src_python/visualizacion.py
  Páginas interactivas:               python src_python/interactivo.py
  Gráficas comparativas y resumen:    python src_python/graficas_comparativas.py

  · Activa antes el entorno de Python: source venv/bin/activate
  · Las figuras y las páginas admiten "pokemon1" "pokemon2" para crear solo esa consulta.
  · Se guardan en results/figuras/ y results/interactivo/ (las páginas se abren
    con el navegador).

Más detalles en README.md
```

Por cada consulta se ejecutan Dijkstra, BFS y DFS con los 3 criterios de conexión y las
2 configuraciones de pesos, y se imprime una tabla por combinación. Por ejemplo (los
tiempos varían con el ordenador):

```text
$ ./grafo_pokemon "Charmander" "charizard"
Comparativa Dijkstra / BFS / DFS (tiempo medio de 100 repeticiones por búsqueda)

========== Criterio: base · Pesos: base (92949 aristas) ==========

Consulta: Charmander -> charizard
  Algoritmo     Coste  Saltos  Visitados   Tiempo(ms)   Camino
  Dijkstra      70.00       1          3       0.0043   charmander -> charizard
  BFS           70.00       1          6       0.0023   charmander -> charizard
  DFS          530.00       5          6       0.0003   charmander -> bulbasaur -> ivysaur -> venusaur -> charmeleon -> charizard

========== Criterio: base · Pesos: habilidades_dominantes (92949 aristas) ==========
...
```

- Los nombres no distinguen mayúsculas y minúsculas.
- En consola, los caminos de más de 6 Pokémon se abrevian; en el CSV van completos.
- Si un Pokémon no existe, se avisa y esa consulta no se guarda:

  ```text
  ⚠️  Pokémon no encontrado: "agumon"
      No está en la base de datos: data/processed/nodos.csv
      Consulta omitida: pikachu -> agumon
  ```

### 2. Consultas de ejemplo: `entrada.txt`

[`entrada.txt`](entrada.txt) es el conjunto de pruebas ya preparado: **16 consultas**
elegidas buscando en los datos (no al azar), agrupadas por lo que demuestran y comentadas
(las líneas con `#` se ignoran). Son las que generan todos los resultados de `results/`.

| Grupo | Consultas | Qué se ve |
|---|---|---|
| 1. Control | charmander → charizard, pikachu → pikachu | Evolución directa (todos coinciden) y el caso origen = destino. |
| 2. Criterio de conexión | pikachu → mewtwo, magikarp → dragonite, entei → bellossom, onix → misdreavus | Al quitar la generación, los caminos se alargan y pasan por Pokémon realmente parecidos. |
| 3. Dijkstra frente a BFS | bulbasaur → piplup, bulbasaur → typhlosion, gyarados → charizard | Mismos saltos con distinto coste, y un rodeo más largo pero más barato. |
| 4. Configuración de pesos | charmander → squirtle, psyduck → bulbasaur, eevee → gengar, wigglytuff → raichu | Al dar más peso a las habilidades, Dijkstra elige otro camino. |
| 5. DFS y casos especiales | mr. mime → tapu koko, pikachu → bulbasaur, eevee → charmander | Nombres con espacios; DFS recorre casi todo el grafo o acierta "por suerte". |

Para probar otras consultas, crea un fichero con el mismo formato (`origen;destino`, una
por línea) y ejecuta `./grafo_pokemon mi_fichero.txt`.

### 3. Figuras de los caminos

```bash
python src_python/visualizacion.py                       # todas las consultas del CSV
python src_python/visualizacion.py "pikachu" "mewtwo"    # solo una (tiene que estar en el CSV)
```

Crea dos imágenes por consulta en [`results/figuras/`](results/figuras/):

- `pikachu_mewtwo_criterios.png`: el camino de Dijkstra con cada criterio de conexión.
- `pikachu_mewtwo_algoritmos.png`: los caminos de Dijkstra, BFS y DFS con el criterio base.

El color del círculo indica si el Pokémon es el origen, un intermedio o el destino, y el de
la línea, la afinidad entre los dos que une (de rojo, poco parecidos, a verde, muy
parecidos). Los caminos de más de 6 Pokémon se dibujan abreviados.

### 4. Gráficas comparativas

```bash
python src_python/graficas_comparativas.py
```

Resume **todas** las consultas del CSV, así que tiene más sentido con varias (por ejemplo,
después de `make run`). Crea la tabla [`results/resumen.csv`](results/resumen.csv) y cuatro
gráficas en [`results/figuras/graficas/`](results/figuras/graficas/):

| Gráfica | Qué compara |
|---|---|
| `1_algoritmos_por_consulta.png` | Coste, nodos visitados y tiempo de Dijkstra, BFS y DFS en cada consulta. |
| `2_panorama.png` | Los 3 algoritmos con cada criterio de conexión y configuración de pesos. |
| `3_criterios_dijkstra.png` | Coste y saltos de Dijkstra según el criterio de conexión. |
| `4_pesos_dijkstra.png` | Coste de Dijkstra según los pesos, y en qué consultas elige otro camino. |

### 5. Páginas interactivas

Cada consulta tiene una página HTML para explorar sus caminos. Las de las 16 consultas de
ejemplo ya están generadas: abre con doble clic cualquier fichero de
[`results/interactivo/`](results/interactivo/). Funcionan en cualquier navegador y sin
conexión. En GitHub solo se ve su código: hay que descargar el repositorio para abrirlas.

```bash
python src_python/interactivo.py                         # todas las consultas del CSV
python src_python/interactivo.py "pikachu" "mewtwo"      # solo una (tiene que estar en el CSV)
xdg-open results/interactivo/pikachu_mewtwo.html         # abrir una desde la terminal
```

En la página se puede:

- **Elegir algoritmo, criterio de conexión y pesos** en los desplegables; el camino y la
  tabla comparativa se actualizan al momento.
- **Arrastrar** los Pokémon o el fondo y hacer **zoom** con la rueda del ratón.
- **Pasar el ratón** por un Pokémon para ver sus datos, o por una línea para ver qué tienen
  en común los dos Pokémon que une.
- **Ver completos los caminos largos** de DFS, que al principio salen abreviados.

---

## Modelo

| Elemento | Definición |
|---|---|
| **Nodo** | Un Pokémon (801): nombre, tipo 1, tipo 2 (vacío en los monotipos), generación y habilidades. |
| **Arista** (criterio base) | Dos Pokémon distintos comparten al menos uno de: tipo 1, tipo 2, un tipo cruzado (tipo 1 de uno = tipo 2 del otro), una habilidad o la generación. |
| **Peso** | `100` + `40` si no comparten tipo 1 + `20` si no comparten tipo 2 (si uno es monotipo: si su tipo no aparece en el otro) + `10` si son de distinta generación − `15` por cada habilidad en común. Mínimo `1`, así que todos los pesos son positivos (válido para Dijkstra). |
| **Afinidad** | `100·(170 − peso)/(170 − 1)`: 100 % = lo más parecido posible y 0 % = lo menos (170 es el peso máximo). |

**Variantes de los experimentos:**

- Criterios de conexión: `base` (92.949 aristas), `sin_generacion` (la generación no crea
  arista; 52.409) y `solo_tipos` (solo tipos y tipos cruzados; 44.964). Los tres grafos
  son conexos.
- Configuraciones de pesos: `base` (las de arriba) y `habilidades_dominantes` (descuento
  de 40 por habilidad común en lugar de 15).
- Por cada consulta: 3 criterios × 2 configuraciones × 3 algoritmos = **18 filas** del CSV.

**Métricas:**

- `coste_total`: suma de los pesos del camino encontrado. En BFS y DFS también se
  calcula, aunque no usen los pesos para buscar.
- `longitud_saltos`: número de aristas del camino.
- `nodos_visitados`: nodos sacados de la cola (BFS), de la pila (DFS) o de la cola de
  prioridad (Dijkstra) y procesados.
- `tiempo_ms`: media de 100 ejecuciones de la búsqueda, tras una de calentamiento.

DFS y Dijkstra se detienen al llegar al destino.

## Resultados

| Fichero | Contenido |
|---|---|
| [`results/resultado.csv`](results/resultado.csv) | 288 filas (16 consultas × 18). Separador `;`; el camino y los pesos de cada tramo van separados por `\|`. |
| [`results/resumen.csv`](results/resumen.csv) | Medias y medianas por criterio × pesos × algoritmo (18 filas). |
| [`results/figuras/`](results/figuras/) | Por consulta: `*_criterios.png` (camino de Dijkstra en los 3 criterios) y `*_algoritmos.png` (Dijkstra vs BFS vs DFS). |
| [`results/figuras/graficas/`](results/figuras/graficas/) | 4 gráficas comparativas. |
| [`results/interactivo/`](results/interactivo/) | Una página HTML por consulta, con desplegables para elegir algoritmo, criterio y pesos. Ver [Páginas interactivas](#5-páginas-interactivas). |

Conclusiones principales:

- **Dijkstra encuentra siempre el camino de menor coste.** BFS lo encuentra en 13 de 16
  consultas con el criterio base, pero solo en 5 con `solo_tipos` y habilidades
  dominantes: la ventaja de Dijkstra crece cuanto menos denso es el grafo.
- **DFS visita pocos nodos, pero sus caminos son enormes** (mediana de 60 a 132 saltos),
  así que no sirve para medir el parecido entre Pokémon.
- **Quitar aristas nunca abarata el camino** de Dijkstra y suele alargarlo (coste medio
  de 145,7 con el criterio base y de 209,2 sin la generación).
- **Los pesos solo afectan a Dijkstra:** con habilidades dominantes cambia de camino en
  15 de las 48 combinaciones de consulta y criterio; BFS y DFS, en ninguna.

![Panorama: Dijkstra, BFS y DFS con cada criterio y configuración de pesos](results/figuras/graficas/2_panorama.png)

### Reproducibilidad

Al repetir la ejecución, los **caminos, costes, saltos y nodos visitados coinciden
exactamente** con los de `results/resultado.csv`. El **tiempo** depende del ordenador y
varía en torno a un 5 % entre ejecuciones: solo es comparable en orden de magnitud.

---

## Estructura del repositorio

```
├── Makefile                      compilación del C++ (make, make run, make clean)
├── entrada.txt                   las 16 consultas de los experimentos, comentadas
├── requirements.txt              librerías de Python
├── data/
│   ├── raw/pokemon.csv           dataset original
│   ├── processed/nodos.csv       dataset preprocesado (Fase A)
│   └── sprites/{num}.png         801 sprites (Fase C)
├── src_python/
│   ├── procesamiento_dataset.py  Fase A: limpieza y exportación de nodos.csv
│   ├── visualizacion.py          Fase C: figuras de los caminos
│   ├── graficas_comparativas.py  Fase C: resumen.csv y gráficas comparativas
│   ├── interactivo.py            Fase C: páginas HTML interactivas
│   ├── plantilla_interactivo.html  plantilla (HTML y JavaScript) que usa interactivo.py
│   └── descargar_sprites.py      solo para volver a descargar los sprites
├── src_cpp/
│   ├── GrafoPokemon.hpp / .cpp   estructuras, construcción del grafo, BFS, DFS y Dijkstra
│   └── main.cpp                  lectura de consultas, experimentos y exportación del CSV
└── results/                      resultados de la entrega (ver arriba)
```

## Datos y créditos

- **Dataset:** *The Complete Pokémon Dataset* (Rounak Banik, Kaggle):
  <https://www.kaggle.com/datasets/rounakbanik/pokemon>. Se incluye en `data/raw/`.
- **Sprites:** repositorio de PokeAPI, <https://github.com/PokeAPI/sprites>.
  Pokémon y sus imágenes © Nintendo / Game Freak / Creatures Inc. Se usan solo con
  fines educativos.

## Uso de IA

Se ha usado IA generativa (Claude Code) como apoyo para revisar el código, implementar
partes de la comparación de algoritmos, las variantes de los experimentos y la
visualización, y redactar documentación. Todo se ha revisado, probado y entendido por
las autoras, y las decisiones de diseño son nuestras. El detalle de qué se hizo con IA
en cada paso está en la memoria de la actividad, que se entrega aparte.
