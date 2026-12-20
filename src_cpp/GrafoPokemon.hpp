#ifndef _GRAFOPOKEMON_
#define _GRAFOPOKEMON_
#include <iostream>
#include <map>
#include <optional>
#include <queue>
#include <stack>
#include <string>
#include <vector>
using namespace std;


struct Nodo {
    int id = -1;        //identificador intero 0...N-1
    int numPokedex = 0;
    string nombre;
    string tipo1;
    string tipo2;
    int generacion = 0;
    vector<string> habilidades;
};

struct Arista {
    int destino = -1;
    double peso = 1.0;
};

struct PesosRegla {
    double peso_base = 100.0;
    double pen_no_mismo_tipo1 = 40.0;
    double pen_no_tipo2_o_monotipo = 20.0;
    double pen_distinta_generacion = 10.0;
    double desc_por_habilidad_comun = 15.0;
    double peso_minimo = 1.0;
};

// Variantes del criterio de conexión, para los experimentos. Deciden SI hay arista entre
// dos Pokémon; el peso (cuánto cuesta) lo sigue decidiendo PesosRegla.
//   BASE:           comparten tipo1, tipo2, cruce de tipos, habilidad o generación.
//   SIN_GENERACION: igual que BASE, pero la generación ya no crea arista.
//   SOLO_TIPOS:     solo tipo1, tipo2 o cruce de tipos (sin habilidades ni generación).
enum class CriterioConexion { BASE, SIN_GENERACION, SOLO_TIPOS };

// Nombre del criterio para la consola y el CSV ("base", "sin_generacion", "solo_tipos").
string nombreCriterio(CriterioConexion criterio);

struct ResultadoRecorrido {
    vector<int> orden_visita;
    vector<int> camino;     //vacío si no hay camido o no se pidió destino
    int saltos = -1;        //nº de aristas en el camino (BFS)
};

struct ResultadoDijkstra {
    vector<double> distancias; //distancia mínima desde origen a cada nodo
    vector<int> camino;         //camino de coste mínimo hasta destino
    double coste_total = -1.0;  //coste mínimo hasta destino
    int nodos_visitados = 0;    //nodos extraídos de la cola de prioridad y procesados
};

class GrafoPokemon {
    private:
        vector<Nodo> nodos;
        map<string, int> nombre_a_id;
        Nodo crearNodo(string linea, int id);

    public:
        vector<vector<Arista>> adyacencia;
        bool cargarNodosCSV(const string &ruta_csv);
        optional<int> buscarIdPorNombre(const std::string& nombre) const;        
        const Nodo* obtenerNodo(int id) const;
        void construirGrafo(const PesosRegla& reglas = PesosRegla{},
                            CriterioConexion criterio = CriterioConexion::BASE);
        long numAristas() const;    // aristas del grafo no dirigido (cada una se cuenta una vez)
        void limpiarAristas();
        double costeCamino(const std::vector<int>& camino) const;
        double pesoArista(int u, int v) const;  // peso de la arista u-v, o -1 si no existe

        vector<int> dfsGrafo() const;
        vector<int> bfsGrafo() const;
        ResultadoRecorrido BFS(int origen, int destino = -1) const;
        ResultadoRecorrido DFS(int origen, int destino = -1) const;
        ResultadoDijkstra Dijkstra(int origen, int destino = -1) const;

        int numNodos() const {
            return nodos.size();
        }
};

#endif