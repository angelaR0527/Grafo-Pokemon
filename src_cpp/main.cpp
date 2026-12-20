#include "GrafoPokemon.hpp"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace {

struct FilaResultado {
    std::string algoritmo;
    std::string origen;
    std::string destino;
    bool existe_camino = false;
    double coste_total = -1.0;
    int longitud_saltos = -1;
    int nodos_visitados = 0;
    double tiempo_ms = 0.0;
    std::vector<int> camino;
    std::string criterio;   // criterio de conexión del grafo ("base", "sin_generacion", ...)
    std::string config_pesos;          // configuración de PesosRegla ("base", ...)
    std::vector<double> pesos_tramos;  // peso de cada arista del camino (para la afinidad)
};

// Configuración de pesos con nombre, para los experimentos.
// Las REGLAS del peso no cambian; solo se prueban otros VALORES para ver si Dijkstra cambia
// de camino según lo que se considere más importante para que dos Pokémon se parezcan.
struct ConfiguracionPesos {
    std::string nombre;
    PesosRegla reglas;
};

std::vector<ConfiguracionPesos> configuracionesPesos() {
    PesosRegla base;                           // los valores del diseño (100/40/20/10/15/1)

    PesosRegla habilidades_dominantes;         // igual que base, pero compartir habilidades
    habilidades_dominantes.desc_por_habilidad_comun = 40.0;  // descuenta 40 en vez de 15

    return {
        {"base", base},
        {"habilidades_dominantes", habilidades_dominantes}
    };
}

std::string recortarEspacios(std::string s) {
    if (!s.empty() && s.back() == '\r') {
        s.pop_back();
    }
    const auto es_espacio = [](unsigned char c) { return std::isspace(c) != 0; };
    const auto ini = std::find_if_not(s.begin(), s.end(), es_espacio);
    const auto fin = std::find_if_not(s.rbegin(), s.rend(), es_espacio).base();
    if (ini >= fin) {
        return "";
    }
    return std::string(ini, fin);
}

bool cargarConsultasDesdeFichero(const std::string& ruta_fichero,
                                   std::vector<std::pair<std::string, std::string>>& consultas) {
    std::ifstream in(ruta_fichero);
    if (!in.is_open()) {
        std::cerr << "❌ Error: no se pudo abrir el fichero de entradas '" << ruta_fichero << "'.\n";
        return false;
    }

    consultas.clear();
    std::string linea;
    std::size_t num_linea = 0;

    while (std::getline(in, linea)) {
        ++num_linea;
        const std::string limpia = recortarEspacios(linea);
        if (limpia.empty() || limpia[0] == '#') {
            continue;
        }

        const std::size_t pos = limpia.find(';');
        if (pos == std::string::npos) {
            std::cerr << "Aviso: linea " << num_linea
                      << " ignorada por no tener formato 'origen;destino': " << limpia << "\n";
            continue;
        }

        const std::string origen = recortarEspacios(limpia.substr(0, pos));
        const std::string destino = recortarEspacios(limpia.substr(pos + 1));

        if (origen.empty() || destino.empty()) {
            std::cerr << "Aviso: linea " << num_linea
                      << " ignorada por tener origen o destino vacio: " << limpia << "\n";
            continue;
        }

        consultas.emplace_back(origen, destino);
    }

    return true;
}

std::string formatearCamino(const GrafoPokemon& grafo,
                           const std::vector<int>& camino,
                           char sep = '|') {
    if (camino.empty()) {
        return "";
    }
    std::ostringstream oss;
    for (std::size_t i = 0; i < camino.size(); ++i) {
        if (i > 0) {
            oss << sep;
        }
        const Nodo* n = grafo.obtenerNodo(camino[i]);
        oss << (n ? n->nombre : std::to_string(camino[i]));
    }
    return oss.str();
}

// Cada búsqueda tarda décimas de milisegundo: una sola medición es muy ruidosa.
// Por eso se repite cada búsqueda y se guarda el tiempo medio. El camino, el coste y los
// nodos visitados son idénticos en todas las repeticiones (los algoritmos son deterministas).
constexpr int REPETICIONES_TIEMPO = 100;

// Ejecuta 'buscar' (una función sin argumentos que lanza un algoritmo) y mide su tiempo medio.
// 1) Una ejecución de calentamiento, sin cronometrar: la primera suele ser más lenta
//    (los datos aún no están en la caché del procesador) y perjudicaría al primer algoritmo.
// 2) REPETICIONES_TIEMPO ejecuciones cronometradas; tiempo medio = total / repeticiones.
// Es una plantilla (template) para poder usarla con BFS/DFS (ResultadoRecorrido) y con
// Dijkstra (ResultadoDijkstra): 'auto' toma el tipo que devuelva cada algoritmo.
template <typename Busqueda>
auto ejecutarYMedir(Busqueda buscar, double& tiempo_medio_ms) {
    using Clock = std::chrono::steady_clock;

    auto resultado = buscar();  // calentamiento (y resultado que se devuelve)

    const auto t0 = Clock::now();
    for (int i = 0; i < REPETICIONES_TIEMPO; ++i) {
        resultado = buscar();
    }
    const auto t1 = Clock::now();

    tiempo_medio_ms = std::chrono::duration<double, std::milli>(t1 - t0).count()
                      / REPETICIONES_TIEMPO;
    return resultado;
}

// Construye la fila de resultados de BFS o DFS (ambos devuelven ResultadoRecorrido).
// BFS y DFS no usan los pesos para buscar, pero el coste de su camino se calcula igual
// (suma de pesos de sus aristas) para poder compararlo con Dijkstra.
FilaResultado filaRecorrido(const GrafoPokemon& grafo,
                            const std::string& algoritmo,
                            const std::string& origen_nombre,
                            const std::string& destino_nombre,
                            const ResultadoRecorrido& res,
                            double tiempo_ms) {
    const bool existe_camino = !res.camino.empty();
    return FilaResultado{
        algoritmo,
        origen_nombre,
        destino_nombre,
        existe_camino,
        existe_camino ? grafo.costeCamino(res.camino) : -1.0,
        existe_camino ? res.saltos : -1,
        static_cast<int>(res.orden_visita.size()),  // nodos sacados de la cola/pila
        tiempo_ms,
        res.camino,
        "", "", {}  // criterio, config_pesos y pesos_tramos: los rellena main
    };
}

// Ejecuta Dijkstra, BFS y DFS para una consulta y devuelve una fila por algoritmo.
std::vector<FilaResultado> evaluarConsulta(const GrafoPokemon& grafo,
                                           const std::string& origen_nombre,
                                           const std::string& destino_nombre,
                                           int origen_id,
                                           int destino_id) {
    std::vector<FilaResultado> filas;

    // --- Dijkstra (usa los pesos: camino de coste mínimo) ---
    double tiempo_dijkstra = 0.0;
    const ResultadoDijkstra res_dijkstra = ejecutarYMedir(
        [&]() { return grafo.Dijkstra(origen_id, destino_id); }, tiempo_dijkstra);

    const bool existe_dijkstra = !res_dijkstra.camino.empty() && res_dijkstra.coste_total >= 0.0;
    filas.push_back(FilaResultado{
        "Dijkstra",
        origen_nombre,
        destino_nombre,
        existe_dijkstra,
        existe_dijkstra ? res_dijkstra.coste_total : -1.0,
        existe_dijkstra ? static_cast<int>(res_dijkstra.camino.size()) - 1 : -1,
        res_dijkstra.nodos_visitados,  // nodos extraídos de la cola de prioridad
        tiempo_dijkstra,
        res_dijkstra.camino,
        "", "", {}  // criterio, config_pesos y pesos_tramos: los rellena main
    });

    // --- BFS (ignora los pesos: camino con menos saltos) ---
    double tiempo_bfs = 0.0;
    const ResultadoRecorrido res_bfs = ejecutarYMedir(
        [&]() { return grafo.BFS(origen_id, destino_id); }, tiempo_bfs);
    filas.push_back(filaRecorrido(grafo, "BFS", origen_nombre, destino_nombre, res_bfs, tiempo_bfs));

    // --- DFS (ignora los pesos: primer camino que encuentra en profundidad) ---
    double tiempo_dfs = 0.0;
    const ResultadoRecorrido res_dfs = ejecutarYMedir(
        [&]() { return grafo.DFS(origen_id, destino_id); }, tiempo_dfs);
    filas.push_back(filaRecorrido(grafo, "DFS", origen_nombre, destino_nombre, res_dfs, tiempo_dfs));

    return filas;
}

// Camino para la consola: si es muy largo (DFS puede dar cientos de nodos) se muestran
// solo el principio y el final. En el CSV siempre se guarda el camino completo.
std::string caminoParaConsola(const GrafoPokemon& grafo, const std::vector<int>& camino) {
    constexpr std::size_t MAX_NODOS = 6;
    if (camino.size() <= MAX_NODOS) {
        const std::string texto = formatearCamino(grafo, camino, '|');
        std::string resultado;
        for (char c : texto) {
            resultado += (c == '|') ? std::string(" -> ") : std::string(1, c);
        }
        return resultado;
    }
    const std::vector<int> inicio(camino.begin(), camino.begin() + 3);
    const std::vector<int> fin(camino.end() - 2, camino.end());
    return caminoParaConsola(grafo, inicio) + " -> ... -> " + caminoParaConsola(grafo, fin)
           + "  (" + std::to_string(camino.size()) + " nodos)";
}

// Tabla comparativa de los tres algoritmos para una consulta.
void imprimirComparativaConsola(const GrafoPokemon& grafo,
                                const std::vector<FilaResultado>& filas_consulta) {
    if (filas_consulta.empty()) {
        return;
    }
    const FilaResultado& primera = filas_consulta.front();
    std::cout << "Consulta: " << primera.origen << " -> " << primera.destino << "\n";
    std::cout << "  " << std::left << std::setw(10) << "Algoritmo"
              << std::right << std::setw(9) << "Coste"
              << std::setw(8) << "Saltos"
              << std::setw(11) << "Visitados"
              << std::setw(13) << "Tiempo(ms)"
              << "   Camino\n";

    for (const FilaResultado& f : filas_consulta) {
        std::cout << "  " << std::left << std::setw(10) << f.algoritmo << std::right;
        if (f.existe_camino) {
            std::cout << std::setw(9) << std::fixed << std::setprecision(2) << f.coste_total
                      << std::setw(8) << f.longitud_saltos
                      << std::setw(11) << f.nodos_visitados
                      << std::setw(13) << std::setprecision(4) << f.tiempo_ms
                      << "   " << caminoParaConsola(grafo, f.camino) << "\n";
        } else {
            std::cout << "   No existe camino entre '" << f.origen << "' y '" << f.destino
                      << "' (visitados: " << f.nodos_visitados << ")\n";
        }
    }
    std::cout << "\n";
}

bool exportarResultadosCSV(const std::string& ruta_salida,
                           const GrafoPokemon& grafo,
                           const std::vector<FilaResultado>& filas) {
    const std::filesystem::path p(ruta_salida);
    if (p.has_parent_path()) {
        std::error_code ec;
        std::filesystem::create_directories(p.parent_path(), ec);
    }

    std::ofstream out(ruta_salida);
    if (!out.is_open()) {
        std::cerr << "❌ Error: no se pudo crear '" << ruta_salida << "'.\n";
        return false;
    }

    // Mismo formato que nodos.csv: ';' entre columnas y '|' dentro de una lista (el camino).
    // Ningún nombre contiene ';' ni '|', así que no hacen falta comillas.
    const char SEP_CSV = ';';

    out << "criterio" << SEP_CSV << "config_pesos" << SEP_CSV
        << "algoritmo" << SEP_CSV << "origen" << SEP_CSV << "destino" << SEP_CSV
        << "existe_camino" << SEP_CSV << "coste_total" << SEP_CSV << "longitud_saltos" << SEP_CSV
        << "nodos_visitados" << SEP_CSV << "tiempo_ms" << SEP_CSV << "camino" << SEP_CSV
        << "pesos_tramos\n";

    for (const auto& f : filas) {
        // Pesos de cada tramo del camino separados por '|' (mismo orden que el camino).
        // Python los convierte en porcentaje de afinidad en la Fase C.
        std::ostringstream tramos;
        for (std::size_t i = 0; i < f.pesos_tramos.size(); ++i) {
            if (i > 0) {
                tramos << '|';
            }
            tramos << f.pesos_tramos[i];
        }

        out << f.criterio << SEP_CSV
            << f.config_pesos << SEP_CSV
            << f.algoritmo << SEP_CSV
            << f.origen << SEP_CSV
            << f.destino << SEP_CSV
            << (f.existe_camino ? "true" : "false") << SEP_CSV
            << (f.existe_camino ? std::to_string(f.coste_total) : "-1") << SEP_CSV
            << (f.existe_camino ? f.longitud_saltos : -1) << SEP_CSV
            << f.nodos_visitados << SEP_CSV
            << std::fixed << std::setprecision(6) << f.tiempo_ms << SEP_CSV
            << (f.existe_camino ? formatearCamino(grafo, f.camino, '|') : "") << SEP_CSV
            << tramos.str() << "\n";
    }

    return true;
}

// Mensaje de ayuda cuando el programa se lanza sin argumentos o con argumentos incorrectos.
void mostrarUso(const std::string& prog) {
    std::cerr << "\n"
              << "📖 Uso:\n\n"
              << "1. Buscar caminos (guarda el resultado en results/resultado.csv)\n\n"
              << "  Comparación entre dos Pokémon:      " << prog << " \"pokemon1\" \"pokemon2\"\n"
              << "  Comparación cargada por fichero:    " << prog << " entrada.txt\n"
              << "\n"
              << "  · Pon cada nombre entre comillas (algunos tienen espacios: \"mr. mime\").\n"
              << "  · El fichero lleva una consulta por línea con el formato origen;destino.\n"
              << "  · entrada.txt ya trae 16 consultas de ejemplo.\n"
              << "  · Cada ejecución sobrescribe el resultado anterior.\n"
              << "\n"
              << "2. Ver los resultados (después del paso 1)\n\n"
              << "  Figuras de los caminos:             python src_python/visualizacion.py\n"
              << "  Páginas interactivas:               python src_python/interactivo.py\n"
              << "  Gráficas comparativas y resumen:    python src_python/graficas_comparativas.py\n"
              << "\n"
              << "  · Activa antes el entorno de Python: source venv/bin/activate\n"
              << "  · Las figuras y las páginas admiten \"pokemon1\" \"pokemon2\" para crear solo esa consulta.\n"
              << "  · Se guardan en results/figuras/ y results/interactivo/ (las páginas se abren\n"
              << "    con el navegador).\n"
              << "\n"
              << "Más detalles en README.md\n"
              << "\n";
}

// Aviso legible cuando un nombre no está en nodos.csv.
void avisarPokemonNoEncontrado(const std::string& nombre, const std::string& ruta_bd) {
    std::cerr << "⚠️  Pokémon no encontrado: \"" << nombre << "\"\n"
              << "    No está en la base de datos: " << ruta_bd << "\n";
}

} // namespace

int main(int argc, char* argv[]) {
    std::vector<std::pair<std::string, std::string>> consultas;
    const std::string prog = (argc > 0) ? argv[0] : "./grafo_pokemon";

    if (argc == 1) {
        // Sin argumentos: solo se muestra la ayuda.
        mostrarUso(prog);
        return 1;
    } else if (argc == 2) {
        // Un argumento: fichero de consultas.
        if (!cargarConsultasDesdeFichero(argv[1], consultas)) {
            std::cerr << "    Si querías comparar dos Pokémon, pasa dos nombres entre comillas.\n";
            mostrarUso(prog);
            return 1;
        }
    } else if (argc == 3 && std::string(argv[1]) == "--batch") {
        // Forma alternativa (equivalente a la anterior): --batch fichero
        if (!cargarConsultasDesdeFichero(argv[2], consultas)) {
            return 1;
        }
    } else if (argc == 3) {
        // Dos argumentos: comparación entre dos Pokémon.
        consultas.emplace_back(argv[1], argv[2]);
    } else {
        // Más de dos palabras: casi seguro un nombre con espacios sin comillas
        // (p. ej. mr. mime tapu koko). Antes se usaban las dos primeras sin avisar.
        std::cerr << "❌ Error: se han recibido " << (argc - 1) << " palabras y se esperaban 2 nombres.\n"
                  << "    Si algún nombre tiene espacios, ponlo entre comillas.\n";
        mostrarUso(prog);
        return 1;
    }

    if (consultas.empty()) {
        std::cerr << "❌ Error: no hay consultas validas para ejecutar.\n";
        return 1;
    }

    const std::string ruta_entrada = "data/processed/nodos.csv";
    const std::string ruta_salida = "results/resultado.csv";

    GrafoPokemon grafo;
    if (!grafo.cargarNodosCSV(ruta_entrada)) {
        return 1;
    }

    // 1) Validar los nombres UNA sola vez (no dependen del criterio), para no repetir los
    //    avisos en cada criterio. Se guardan las consultas válidas con sus ids.
    struct ConsultaValida {
        std::string origen_nombre;
        std::string destino_nombre;
        int origen_id;
        int destino_id;
    };
    std::vector<ConsultaValida> validas;
    int consultas_omitidas = 0;

    for (const auto& [origen_nombre, destino_nombre] : consultas) {
        const auto id_ini = grafo.buscarIdPorNombre(origen_nombre);
        const auto id_fin = grafo.buscarIdPorNombre(destino_nombre);

        if (!id_ini.has_value() || !id_fin.has_value()) {
            // Se avisa de cada nombre que falte por separado, para saber cuál es.
            if (!id_ini.has_value()) {
                avisarPokemonNoEncontrado(origen_nombre, ruta_entrada);
            }
            if (!id_fin.has_value()) {
                avisarPokemonNoEncontrado(destino_nombre, ruta_entrada);
            }
            std::cerr << "    Consulta omitida: " << origen_nombre << " -> " << destino_nombre << "\n\n";
            // Un nombre inexistente es un error al escribir, no un resultado: no se guarda
            // en el CSV. (Distinto de "no existe camino", que sí es un resultado y se guarda.)
            ++consultas_omitidas;
            continue;
        }
        // Se guarda el nombre de la base de datos (en minúsculas), no el que se ha escrito:
        // así los scripts de Python encuentran la consulta aunque se use "Pikachu".
        validas.push_back(ConsultaValida{grafo.obtenerNodo(*id_ini)->nombre,
                                         grafo.obtenerNodo(*id_fin)->nombre, *id_ini, *id_fin});
    }

    // 2) Para cada criterio de conexión y cada configuración de pesos: construir su grafo y
    //    lanzar todas las consultas con los tres algoritmos. Así un solo "make run" genera
    //    el experimento completo: 3 criterios × 2 configuraciones × 3 algoritmos por consulta.
    const std::vector<CriterioConexion> criterios = {
        CriterioConexion::BASE,
        CriterioConexion::SIN_GENERACION,
        CriterioConexion::SOLO_TIPOS
    };
    const std::vector<ConfiguracionPesos> configuraciones = configuracionesPesos();

    std::vector<FilaResultado> filas;
    filas.reserve(validas.size() * criterios.size() * configuraciones.size() * 3);

    if (!validas.empty()) {
        std::cout << "Comparativa Dijkstra / BFS / DFS (tiempo medio de "
                  << REPETICIONES_TIEMPO << " repeticiones por búsqueda)\n\n";
    }

    for (const CriterioConexion criterio : criterios) {
        for (const ConfiguracionPesos& config : configuraciones) {
            if (validas.empty()) {
                break;
            }
            grafo.construirGrafo(config.reglas, criterio);
            std::cout << "========== Criterio: " << nombreCriterio(criterio)
                      << " · Pesos: " << config.nombre
                      << " (" << grafo.numAristas() << " aristas) ==========\n\n";

            for (const ConsultaValida& c : validas) {
                std::vector<FilaResultado> filas_consulta = evaluarConsulta(
                    grafo, c.origen_nombre, c.destino_nombre, c.origen_id, c.destino_id);
                for (FilaResultado& f : filas_consulta) {
                    f.criterio = nombreCriterio(criterio);
                    f.config_pesos = config.nombre;
                    // Los pesos se leen ahora, mientras este grafo está construido
                    // (en la siguiente vuelta se reconstruye con otros pesos).
                    for (std::size_t i = 0; i + 1 < f.camino.size(); ++i) {
                        f.pesos_tramos.push_back(grafo.pesoArista(f.camino[i], f.camino[i + 1]));
                    }
                }
                imprimirComparativaConsola(grafo, filas_consulta);
                filas.insert(filas.end(), filas_consulta.begin(), filas_consulta.end());
            }
        }
    }

    // Si ninguna consulta es válida no se toca el CSV, para no sobrescribir con nada
    // los resultados de una ejecución anterior (por ejemplo, por una errata en un nombre).
    if (filas.empty()) {
        std::cerr << "No se ha generado " << ruta_salida << ": ninguna consulta válida.\n"
                  << "    Se conservan los resultados anteriores (si los había).\n";
        return 1;
    }

    if (exportarResultadosCSV(ruta_salida, grafo, filas)) {
        std::cout << "Resultados guardados en " << ruta_salida
                  << " (" << filas.size() << " fila(s)";
        if (consultas_omitidas > 0) {
            std::cout << ", " << consultas_omitidas << " consulta(s) omitida(s)";
        }
        std::cout << ")\n";
    }

    return 0;
}