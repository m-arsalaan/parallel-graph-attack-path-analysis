#include <algorithm>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
#include <omp.h>

using namespace std;

int main(int argc, char* argv[]) {
    if (argc != 4) {
        cerr << "Usage: " << argv[0]
             << " <graph.csv> <source> <target>\n";
        return 1;
    }

    ifstream file(argv[1]);
    if (!file) {
        cerr << "Error: Cannot open graph file.\n";
        return 1;
    }

    // Step 1: Load directed graph from CSV
    vector<pair<int, int>> edges;
    string line;
    int max_node = -1;

    getline(file, line);

    while (getline(file, line)) {
        if (line.empty()) continue;

        size_t comma = line.find(',');
        if (comma == string::npos) {
            cerr << "Error: Invalid CSV row.\n";
            return 1;
        }

        int u = stoi(line.substr(0, comma));
        int v = stoi(line.substr(comma + 1));

        if (u < 0 || v < 0) {
            cerr << "Error: Node IDs must be non-negative.\n";
            return 1;
        }

        edges.push_back({u, v});
        max_node = max(max_node, max(u, v));
    }

    int source = stoi(argv[2]);
    int target = stoi(argv[3]);

    if (source < 0 || target < 0 || max_node < 0 ||
        source > max_node || target > max_node) {
        cerr << "Error: Invalid source or target.\n";
        return 1;
    }

    int n = max_node + 1;

    // Step 2: Construct adjacency list
    vector<vector<int>> graph(n);

    for (auto [u, v] : edges) {
        graph[u].push_back(v);
    }

    // Step 3: Initialize BFS frontier
    vector<int> distance(n, -1);
    vector<int> parent(n, -1);
    vector<int> frontier = {source};

    distance[source] = 0;
    int level = 0;

    // Keep the configured worker count fixed
    omp_set_dynamic(0);

    // Measure BFS traversal only
    auto start = chrono::steady_clock::now();

    // Step 4: Parallel, level-synchronous BFS
    while (!frontier.empty()) {
        vector<int> next_frontier;

        #pragma omp parallel
        {
            // Each thread collects its own discoveries
            vector<int> local_next;

            #pragma omp for schedule(static)
            for (size_t i = 0; i < frontier.size(); i++) {
                int u = frontier[i];

                for (int v : graph[u]) {
                    int expected = -1;

                    // Only one thread can discover a node
                    bool discovered =
                        __atomic_compare_exchange_n(
                            &distance[v],
                            &expected,
                            level + 1,
                            false,
                            __ATOMIC_RELAXED,
                            __ATOMIC_RELAXED
                        );

                    if (discovered) {
                        parent[v] = u;
                        local_next.push_back(v);
                    }
                }
            }

            // Merge local discoveries safely
            #pragma omp critical
            {
                next_frontier.insert(
                    next_frontier.end(),
                    local_next.begin(),
                    local_next.end()
                );
            }
        }

        frontier.swap(next_frontier);
        level++;
    }

    auto end = chrono::steady_clock::now();

    double time_ms =
        chrono::duration<double, milli>(end - start).count();

    // Step 5: Count reachable nodes
    int reachable = 0;

    for (int d : distance) {
        if (d != -1) reachable++;
    }

    cout << "Total nodes: " << n << "\n";
    cout << "Total edges: " << edges.size() << "\n";
    cout << "Reachable nodes: " << reachable << "\n";

    // Step 6: Reconstruct one shortest path
    if (distance[target] == -1) {
        cout << "Target is unreachable.\n";
    } else {
        cout << "Shortest distance: "
             << distance[target] << "\n";

        vector<int> path;

        for (int v = target; v != -1; v = parent[v]) {
            path.push_back(v);
        }

        reverse(path.begin(), path.end());

        cout << "Shortest path: ";

        for (size_t i = 0; i < path.size(); i++) {
            if (i > 0) cout << " -> ";
            cout << path[i];
        }

        cout << "\n";
    }

    cout << fixed << setprecision(6);
    cout << "BFS execution time: "
         << time_ms << " ms\n";

    return 0;
}
