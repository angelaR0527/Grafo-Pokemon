#include <algorithm>
#include <charconv>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <vector>
#include "GrafoPokemon.hpp"
using namespace std;


//Funciones auxiliares
int entero(string numero) {     //cconvierte una cadena de texto numérica a un entero
    int valor = 0;
    from_chars(numero.data(), numero.data() + numero.size(), valor);
    return valor;
}

string minusculas(string texto) {   //convierte una cadena de texto a minúsculas
    string resultado;
    for (char c: texto) {
        resultado.push_back(tolower(c));
    }
    return resultado;
}


//Funciones auxiliares para Nodos
vector<string> dividirHabilidades(string texto, char delim) {  //separa los campos del texto que contiene las habilidades
    vector<string> habilidades;
    string habilidad;
    stringstream input_stringstream(texto);
    
    while(getline(input_stringstream, habilidad, delim)) {
        habilidades.push_back(habilidad);
    }

    return habilidades;
}

Nodo GrafoPokemon::crearNodo(string linea, int id) {
    string numPokedex, generacion, nombre, tipo1, tipo2, habilidades;
    
    stringstream input_stringstream(linea);
    getline(input_stringstream, numPokedex, ';');
    getline(input_stringstream, nombre, ';');
    getline(input_stringstream, tipo1, ';');
    getline(input_stringstream, tipo2, ';');
    getline(input_stringstream, generacion, ';');
    getline(input_stringstream, habilidades, ';');

    Nodo nodo;
    nodo.id = id;
    nodo.numPokedex = entero(numPokedex);
    nodo.nombre = minusculas(nombre);
    nodo.tipo1 = minusculas(tipo1);
    nodo.tipo2 = minusculas(tipo2);
    nodo.generacion = entero(generacion);
    nodo.habilidades = dividirHabilidades(habilidades, '|');

    return nodo;
}

int contarHabilidadesComunes(const vector<string>& h1, const vector<string>& h2) {
    int comunes = 0;
    for (const string& hab1 : h1) {
        for (const string& hab2 : h2) {
            if (hab1 == hab2) {
                ++comunes;
                break;
            }
        }
    }
    return comunes;
}

string nombreCriterio(CriterioConexion criterio) {
    switch (criterio) {
        case CriterioConexion::BASE:           return "base";
        case CriterioConexion::SIN_GENERACION: return "sin_generacion";
        case CriterioConexion::SOLO_TIPOS:     return "solo_tipos";
    }
    return "desconocido";
}

bool cumpleCriterioConexion(const Nodo& a, const Nodo& b, CriterioConexion criterio) {
    const bool mismo_tipo1 = (!a.tipo1.empty() && a.tipo1 == b.tipo1);
    const bool mismo_tipo2 = (!a.tipo2.empty() && !b.tipo2.empty() && a.tipo2 == b.tipo2);
    const bool cruza_tipos = (!a.tipo1.empty() && !b.tipo2.empty() && a.tipo1 == b.tipo2) ||
                              (!b.tipo1.empty() && !a.tipo2.empty() && b.tipo1 == a.tipo2);
    const bool comparte_tipo = mismo_tipo1 || mismo_tipo2 || cruza_tipos;
    const bool hab_comun = (contarHabilidadesComunes(a.habilidades, b.habilidades) > 0);
    const bool misma_gen = (a.generacion == b.generacion);

    switch (criterio) {
        case CriterioConexion::BASE:           // criterio original, sin cambios
            return comparte_tipo || hab_comun || misma_gen;
        case CriterioConexion::SIN_GENERACION: // la generación ya no basta para conectar
            return comparte_tipo || hab_comun;
        case CriterioConexion::SOLO_TIPOS:     // solo cuentan los tipos
            return comparte_tipo;
    }
    return false;
}

double calcularPesoArista(const Nodo& a, const Nodo& b, const PesosRegla reglas) {
    double coste = reglas.peso_base;

    // 1. Criterio más importante: tipo1
    if (a.tipo1 != b.tipo1) {
        coste += reglas.pen_no_mismo_tipo1;
    }

    // 2. Tipo secundario / caso monotipo (tipo2 vacío)
    const bool a_monotipo = a.tipo2.empty();
    const bool b_monotipo = b.tipo2.empty();

    if (!a_monotipo && !b_monotipo) {
        if (a.tipo2 != b.tipo2) {
            coste += reglas.pen_no_tipo2_o_monotipo;
        }
    } else if (a_monotipo && !b_monotipo) {
        // 'a' no tiene tipo2: si no coincide con tipo1 ni con tipo2 de 'b', penaliza
        if (a.tipo1 != b.tipo1 && a.tipo1 != b.tipo2) {
            coste += reglas.pen_no_tipo2_o_monotipo;
        }
    } else if (!a_monotipo && b_monotipo) {
        // 'b' no tiene tipo2: si no coincide con tipo1 ni con tipo2 de 'a', penaliza
        if (b.tipo1 != a.tipo1 && b.tipo1 != a.tipo2) {
            coste += reglas.pen_no_tipo2_o_monotipo;
        }
    } else {
        // Ambos monotipos: si ya coincidían en tipo1 no hay extra; si no, ya penalizó tipo1
    }

    // 3. Habilidades compartidas: más habilidades en común -> menor coste
    const int comunes = contarHabilidadesComunes(a.habilidades, b.habilidades);
    coste -= comunes * reglas.desc_por_habilidad_comun;

    // 4. Generación: misma generación no penaliza; distinta aplica una penalización fija
    if (a.generacion != b.generacion) {
        coste += reglas.pen_distinta_generacion;
    }

    if (coste < reglas.peso_minimo) {
        coste = reglas.peso_minimo;
    }
    return coste;
}


//Métodos de la clase
bool GrafoPokemon::cargarNodosCSV(const string &ruta_csv) {
    ifstream archivo(ruta_csv);
    if (!archivo.is_open()) {
        cerr << "Error: No se pudo abrir el archivo " << ruta_csv << "\n";
        return false;
    }

    nodos.clear();
    adyacencia.clear();
    nombre_a_id.clear();

    string linea;
    bool es_cabecera = true;

    int id = 0;
    while(getline(archivo, linea)) {
        if (linea.empty() || linea == "\r") {
            continue;
        }

        if (es_cabecera) {
            es_cabecera = false;
            continue;
        }

        Nodo nuevoNodo = crearNodo(linea, id);
        string clave = nuevoNodo.nombre;

        nodos.push_back(std::move(nuevoNodo));
        nombre_a_id.emplace(std::move(clave), id);

        id++;
    }
    adyacencia.resize(nodos.size());
    return true;
}

optional<int> GrafoPokemon::buscarIdPorNombre(const std::string& nombre) const {
    const auto it = nombre_a_id.find(minusculas(nombre));
    if (it == nombre_a_id.end()) {
        return std::nullopt;
    }
    return it->second;
}

const Nodo* GrafoPokemon::obtenerNodo(int id) const {
    if (id < 0 || id >= (int)nodos.size()) {
        return NULL;
    }
    return &nodos[id];
}

void GrafoPokemon::limpiarAristas() {
    for (auto& vec : adyacencia) {
        vec.clear();
    }
}

long GrafoPokemon::numAristas() const {
    long total = 0;
    for (const auto& vecinos : adyacencia) {
        total += static_cast<long>(vecinos.size());
    }
    return total / 2;  // no dirigido: cada arista está en adyacencia[i] y en adyacencia[j]
}

void GrafoPokemon::construirGrafo(const PesosRegla& reglas, CriterioConexion criterio) {
    limpiarAristas();
    const int n = numNodos();

    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            if (cumpleCriterioConexion(nodos[i], nodos[j], criterio)) {
                const double peso = calcularPesoArista(nodos[i], nodos[j], reglas);
                adyacencia[i].push_back(Arista{j, peso});
                adyacencia[j].push_back(Arista{i, peso});
            }
        }
    }
}

double GrafoPokemon::pesoArista(int u, int v) const {
    if (u < 0 || u >= numNodos()) {
        return -1.0;
    }
    for (const Arista& ar : adyacencia[u]) {
        if (ar.destino == v) {
            return ar.peso;
        }
    }
    return -1.0;  // no hay arista entre u y v
}

double GrafoPokemon::costeCamino(const std::vector<int>& camino) const {
    if (camino.size() < 2) {
        return 0.0;
    }

    double coste = 0.0;
    for (std::size_t i = 0; i + 1 < camino.size(); ++i) {
        const int u = camino[i];
        const int v = camino[i + 1];

        if (u < 0 || u >= numNodos()) {
            return -1.0;
        }

        bool encontrada = false;
        for (const Arista& ar : adyacencia[u]) {
            if (ar.destino == v) {
                coste += ar.peso;
                encontrada = true;
                break;
            }
        }
        if (!encontrada) {
            return -1.0;
        }
    }
    return coste;
}


//DFS, BFS y Djstramkwjnd
vector<int> reconstruirCamino(int origen, int destino, const vector<int>& padre) {
    if (destino < 0 || destino >= (int)padre.size()) {
        return {};
    }
    if (origen == destino) {
        return {origen};
    }
    if (padre[destino] == -1) {
        return {}; // No alcanzable
    }

    vector<int> camino;
    for (int actual = destino; actual != -1; actual = padre[actual]) {
        camino.push_back(actual);
    }
    reverse(camino.begin(), camino.end());
    return camino;
}

void dfsVisita(int v, int destino, bool& encontrado,
               const vector<vector<Arista>>& adyacencia,
               vector<bool>& visitado,
               vector<int>& padre,
               vector<int>& orden_visita) {
    visitado[v] = true;
    orden_visita.push_back(v);

    if (destino != -1 && v == destino) {
        encontrado = true;
        return;
    }

    for (const Arista& ar : adyacencia[v]) {
        const int u = ar.destino;
        if (!visitado[u]) {
            padre[u] = v;
            dfsVisita(u, destino, encontrado, adyacencia, visitado, padre, orden_visita);
            if (encontrado) {
                return;
            }
        }
    }
}

ResultadoRecorrido GrafoPokemon::DFS(int origen, int destino) const {
    ResultadoRecorrido res;
    const int n = numNodos();
    if (origen < 0 || origen >= n) {
        return res;
    }

    vector<bool> visitado(n, false);
    vector<int> padre(n, -1);
    bool encontrado = false;

    dfsVisita(origen, destino, encontrado, adyacencia, visitado, padre, res.orden_visita);

    if (destino != -1) {
        res.camino = reconstruirCamino(origen, destino, padre);
        if (!res.camino.empty()) {
            res.saltos = (int)res.camino.size() - 1;
        }
    }
    return res;
}

vector<int> GrafoPokemon::dfsGrafo() const {
    const int n = numNodos();
    vector<bool> visitado(n, false);
    vector<int> padre(n, -1);
    vector<int> orden_total;
    bool ignorar_destino = false;

    for (int i = 0; i < n; ++i) {
        if (!visitado[i]) {
            dfsVisita(i, -1, ignorar_destino, adyacencia, visitado, padre, orden_total);
        }
    }
    return orden_total;
}


void bfsVisita(int s, int destino,
               const vector<vector<Arista>>& adyacencia,
               vector<bool>& visitado,
               vector<int>& padre,
               vector<int>& orden_visita) {
    const int n = (int)adyacencia.size();
    if (s < 0 || s >= n || visitado[s]) {
        return;
    }

    queue<int> cola;
    visitado[s] = true;
    cola.push(s);

    while (!cola.empty()) {
        const int v = cola.front();
        cola.pop();
        orden_visita.push_back(v);

        if (destino != -1 && v == destino) {
            break;
        }

        for (const Arista& ar : adyacencia[v]) {
            const int u = ar.destino;
            if (!visitado[u]) {
                visitado[u] = true;
                padre[u] = v;
                cola.push(u);
            }
        }
    }
}

ResultadoRecorrido GrafoPokemon::BFS(int origen, int destino) const {
    ResultadoRecorrido res;
    const int n = numNodos();
    if (origen < 0 || origen >= n) {
        return res;
    }

    vector<bool> visitado(n, false);
    vector<int> padre(n, -1);

    bfsVisita(origen, destino, adyacencia, visitado, padre, res.orden_visita);

    if (destino != -1) {
        res.camino = reconstruirCamino(origen, destino, padre);
        if (!res.camino.empty()) {
            res.saltos = (int)res.camino.size() - 1;
        }
    }
    return res;
}

std::vector<int> GrafoPokemon::bfsGrafo() const {
    const int n = numNodos();
    vector<bool> visitado(n, false);
    vector<int> padre(n, -1);
    vector<int> orden_total;

    for (int i = 0; i < n; ++i) {
        if (!visitado[i]) {
            bfsVisita(i, -1, adyacencia, visitado, padre, orden_total);
        }
    }
    return orden_total;
}

ResultadoDijkstra GrafoPokemon::Dijkstra(int origen, int destino) const {
    ResultadoDijkstra res;
    const int n = numNodos();
    if (origen < 0 || origen >= n) {
        return res;
    }

    constexpr double INF = numeric_limits<double>::infinity();
    res.distancias.assign(n, INF);
    vector<int> padre(n, -1);

    using Par = std::pair<double, int>;
    priority_queue<Par, vector<Par>, greater<Par>> pq;

    res.distancias[origen] = 0.0;
    pq.push({0.0, origen});

    while (!pq.empty()) {
        const auto [dist_actual, u] = pq.top();
        pq.pop();

        if (dist_actual > res.distancias[u]) {
            continue; // Entrada obsoleta en la cola de prioridad
        }
        // Nodo visitado de verdad: su distancia ya es definitiva. Las entradas obsoletas
        // (descartadas arriba) no cuentan. El destino sí cuenta, igual que en BFS y DFS.
        ++res.nodos_visitados;

        if (destino != -1 && u == destino) {
            break;
        }

        for (const Arista& ar : adyacencia[u]) {
            const int v = ar.destino;
            const double nueva_dist = dist_actual + ar.peso;
            if (nueva_dist < res.distancias[v]) {
                res.distancias[v] = nueva_dist;
                padre[v] = u;
                pq.push({nueva_dist, v});
            }
        }
    }

    if (destino != -1 && destino >= 0 && destino < n && res.distancias[destino] < INF) {
        res.coste_total = res.distancias[destino];
        res.camino = reconstruirCamino(origen, destino, padre);
    }
    return res;
}