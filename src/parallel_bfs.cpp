#include <algorithm>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
#include <omp.h>       // OpenMP for parallel execution using CPU threads

using namespace std;

int main(int argc, char* argv[]) {

    // ---------------------------------------------------------
    // STEP 1: READ COMMAND-LINE ARGUMENTS
    // Expected arguments:
    // 1. Graph CSV file
    // 2. Source node
    // 3. Target node
    // ---------------------------------------------------------

    if (argc != 4) {
        cerr << "Usage: " << argv[0]
             << " <graph.csv> <source> <target>\n";
        return 1;
    }

    // Open the graph CSV file.
    ifstream file(argv[1]);

    if (!file) {
        cerr << "Error: Cannot open graph file.\n";
        return 1;
    }

    // ---------------------------------------------------------
    // STEP 2: LOAD THE DIRECTED GRAPH
    // Each edge is stored as a pair (u, v).
    // This represents a directed connection u -> v.
    // ---------------------------------------------------------

    vector<pair<int, int>> edges;
    string line;
    int max_node = -1;

    // Skip the CSV header.
    getline(file, line);

    // Read the graph one line at a time.
    while (getline(file, line)) {

        // Ignore empty lines.
        if (line.empty()) continue;

        // Find the comma separating the two node IDs.
        size_t comma = line.find(',');

        if (comma == string::npos) {
            cerr << "Error: Invalid CSV row.\n";
            return 1;
        }

        // Extract and convert source and destination node IDs.
        int u = stoi(line.substr(0, comma));
        int v = stoi(line.substr(comma + 1));

        // Node IDs must be non-negative.
        if (u < 0 || v < 0) {
            cerr << "Error: Node IDs must be non-negative.\n";
            return 1;
        }

        // Store the directed edge.
        edges.push_back({u, v});

        // Track the largest node ID to determine graph size.
        max_node = max(max_node, max(u, v));
    }

    // Read source and target node IDs from command-line arguments.
    int source = stoi(argv[2]);
    int target = stoi(argv[3]);

    // Validate source, target, and graph contents.
    if (source < 0 || target < 0 || max_node < 0 ||
        source > max_node || target > max_node) {
        cerr << "Error: Invalid source or target.\n";
        return 1;
    }

    // Total node-ID range, from 0 to max_node.
    int n = max_node + 1;

    // ---------------------------------------------------------
    // STEP 3: CONSTRUCT THE ADJACENCY LIST
    // graph[u] stores all outgoing neighbors of node u.
    // We use an adjacency list to represent the graph.
    // ---------------------------------------------------------

    vector<vector<int>> graph(n);

    for (auto [u, v] : edges) {
        graph[u].push_back(v);
    }

    // ---------------------------------------------------------
    // STEP 4: INITIALIZE BFS DATA STRUCTURES
    //
    // distance:
    // Stores the shortest distance from source.
    // -1 means the node has not been visited.
    //
    // parent:
    // Stores the previous node used to reach each node.
    // It is used later to reconstruct the shortest path.
    //
    // frontier:
    // Contains nodes waiting to be explored at the current
    // BFS level.
    // ---------------------------------------------------------

    vector<int> distance(n, -1);
    vector<int> parent(n, -1);
    vector<int> frontier = {source};

    // The source has distance zero from itself.
    distance[source] = 0;

    // Tracks the current BFS level.
    int level = 0;

    // Disable automatic OpenMP adjustment of the thread count.
    // The configured worker count remains fixed.
    omp_set_dynamic(0);

    // ---------------------------------------------------------
    // STEP 5: START BFS TIMER
    // We measure BFS traversal only, excluding CSV loading
    // and adjacency-list construction.
    // ---------------------------------------------------------

    auto start = chrono::steady_clock::now();

    // ---------------------------------------------------------
    // STEP 6: PARALLEL LEVEL-SYNCHRONOUS BFS
    //
    // BFS explores the graph level by level.
    // OpenMP distributes the current frontier among threads.
    // Each thread processes its assigned nodes concurrently.
    // ---------------------------------------------------------

    while (!frontier.empty()) {

        // Stores nodes discovered for the next BFS level.
        vector<int> next_frontier;

        // Create an OpenMP parallel region.
        #pragma omp parallel
        {

            // Each thread has its own vector for newly discovered
            // nodes. This reduces conflicts between threads.
            vector<int> local_next;

            // Divide current frontier iterations among threads.
            // Static scheduling assigns chunks of iterations
            // to threads in a predetermined manner.
            #pragma omp for schedule(static)
            for (size_t i = 0; i < frontier.size(); i++) {

                // Get the current node being explored.
                int u = frontier[i];

                // Visit all outgoing neighbors of node u.
                for (int v : graph[u]) {

                    // We expect an undiscovered node to have distance -1.
                    int expected = -1;

                    // Atomic compare-and-swap:
                    // Change distance[v] from -1 to level + 1.
                    //
                    // Only one thread can successfully claim a node.
                    // This prevents multiple threads from discovering
                    // the same node simultaneously.
                    bool discovered =
                        __atomic_compare_exchange_n(
                            &distance[v],
                            &expected,
                            level + 1,
                            false,
                            __ATOMIC_RELAXED,
                            __ATOMIC_RELAXED
                        );

                    // If this thread discovered the node first:
                    if (discovered) {

                        // Save the current node as its parent.
                        parent[v] = u;

                        // Add the discovered node to this thread's
                        // private next-frontier vector.
                        local_next.push_back(v);
                    }
                }
            }

            // -------------------------------------------------
            // MERGE THREAD-LOCAL DISCOVERIES
            //
            // Critical section ensures only one thread at a time
            // modifies the shared next_frontier vector.
            // This prevents simultaneous vector modifications.
            // -------------------------------------------------

            #pragma omp critical
            {
                next_frontier.insert(
                    next_frontier.end(),
                    local_next.begin(),
                    local_next.end()
                );
            }
        }

        // The current BFS level is complete.
        // Move newly discovered nodes into the current frontier.
        frontier.swap(next_frontier);

        // Move to the next BFS level.
        level++;
    }

    // Stop the BFS traversal timer.
    auto end = chrono::steady_clock::now();

    // Convert elapsed time into milliseconds.
    double time_ms =
        chrono::duration<double, milli>(end - start).count();

    // ---------------------------------------------------------
    // STEP 7: COUNT REACHABLE NODES
    //
    // A node is reachable if its distance is not -1.
    // ---------------------------------------------------------

    int reachable = 0;

    for (int d : distance) {
        if (d != -1) reachable++;
    }

    // Display basic graph information.
    cout << "Total nodes: " << n << "\n";
    cout << "Total edges: " << edges.size() << "\n";
    cout << "Reachable nodes: " << reachable << "\n";

    // ---------------------------------------------------------
    // STEP 8: RECONSTRUCT THE SHORTEST PATH
    //
    // BFS stores parent information when a node is discovered.
    // Starting from the target, follow parent pointers backward
    // until reaching the source.
    // ---------------------------------------------------------

    if (distance[target] == -1) {

        // The target was never visited from the source.
        cout << "Target is unreachable.\n";

    } else {

        // BFS distance gives the shortest number of edges.
        cout << "Shortest distance: "
             << distance[target] << "\n";

        vector<int> path;

        // Follow parent pointers from target back to source.
        for (int v = target; v != -1; v = parent[v]) {
            path.push_back(v);
        }

        // The path was collected backward, so reverse it.
        reverse(path.begin(), path.end());

        // Display the path in source-to-target order.
        cout << "Shortest path: ";

        for (size_t i = 0; i < path.size(); i++) {

            if (i > 0) cout << " -> ";

            cout << path[i];
        }

        cout << "\n";
    }

    // ---------------------------------------------------------
    // STEP 9: DISPLAY EXECUTION TIME
    // setprecision(6) displays six digits after the decimal.
    // ---------------------------------------------------------

    cout << fixed << setprecision(6);

    cout << "BFS execution time: "
         << time_ms << " ms\n";

    return 0;
}
