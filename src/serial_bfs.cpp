#include <algorithm>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <queue>
#include <string>
#include <utility>
#include <vector>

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

    // Step 1: Read directed edges from CSV
    vector<pair<int, int>> edges;
    string line;
    int max_node = -1;

    getline(file, line);  // Skip CSV header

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

    // Step 3: Initialize BFS
    vector<int> distance(n, -1);
    vector<int> parent(n, -1);
    queue<int> q;

    distance[source] = 0;
    q.push(source);

    // Measure BFS processing time only
    auto start = chrono::steady_clock::now();

    // Step 4: Sequential BFS
    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int v : graph[u]) {
            if (distance[v] == -1) {
                distance[v] = distance[u] + 1;
                parent[v] = u;
                q.push(v);
            }
        }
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
