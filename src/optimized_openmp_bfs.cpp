#include <omp.h>
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace std;

int main(int argc, char* argv[]) {
    try {
        // Expected arguments: graph file, source node and target node.
        if (argc != 4) {
            cerr << "Usage: " << argv[0]
                 << " <graph.csv> <source> <target>\n";
            return 1;
        }

        // Open the CSV file containing the graph's edge list.
        ifstream file(argv[1]);
        if (!file)
            throw runtime_error("Cannot open graph file.");

        int source = stoi(argv[2]);
        int target = stoi(argv[3]);

        string line;

        // Read and skip the CSV header.
        if (!getline(file, line))
            throw runtime_error("Empty graph file.");

        // Temporarily store edges as (source, destination) pairs.
        vector<pair<int, int>> edges;
        int max_node = -1;

        while (getline(file, line)) {
            if (line.empty()) continue;

            // Extract the two node IDs from each CSV row.
            size_t comma = line.find(',');
            if (comma == string::npos)
                throw runtime_error("Invalid CSV row.");

            int u = stoi(line.substr(0, comma));
            int v = stoi(line.substr(comma + 1));

            if (u < 0 || v < 0)
                throw runtime_error("Negative node ID.");

            edges.emplace_back(u, v);

            // Track the largest node ID to determine graph size.
            max_node = max(max_node, max(u, v));
        }

        int n = max_node + 1;

        // Validate graph size and source/target node IDs.
        if (n == 0 || source < 0 || target < 0 ||
            source >= n || target >= n)
            throw runtime_error("Invalid graph/source/target.");

        size_t m = edges.size();

        // Construct Compressed Sparse Row (CSR) graph storage.
        // offsets identifies where each vertex's neighbors begin and end.
        vector<size_t> offsets(n + 1, 0);

        // Count the outgoing edges of each vertex.
        for (const auto& edge : edges)
            ++offsets[edge.first + 1];

        // Convert edge counts into cumulative offsets.
        // The neighbors of vertex u are stored between
        // offsets[u] and offsets[u + 1] - 1.
        for (int i = 1; i <= n; ++i)
            offsets[i] += offsets[i - 1];

        // Store all destination vertices in one contiguous array.
        vector<int> neighbors(m);

        // Temporary positions help place edges in the correct CSR locations.
        vector<size_t> position = offsets;

        for (const auto& edge : edges)
            neighbors[position[edge.first]++] = edge.second;

        // Release temporary memory after CSR construction.
        vector<pair<int, int>>().swap(edges);
        vector<size_t>().swap(position);

        // distance stores shortest distance from the source.
        // parent stores the previous vertex for path reconstruction.
        // -1 means that a vertex has not been discovered.
        vector<int> distance(n, -1);
        vector<int> parent(n, -1);

        // Start BFS with the source vertex at level zero.
        vector<int> frontier = {source};
        distance[source] = 0;

        // Disable dynamic adjustment of the OpenMP thread count.
        omp_set_dynamic(0);

        // Get the maximum number of threads available for this run.
        int threads = omp_get_max_threads();

        // Create one reusable next-frontier buffer for each thread.
        // This avoids multiple threads modifying the same vector.
        vector<vector<int>> local_buffers(threads);

        int level = 0;

        // Start timing after input reading and CSR graph construction.
        auto start = chrono::steady_clock::now();

        // Process BFS one level at a time.
        while (!frontier.empty()) {

            // Clear previous-level discoveries from each thread's buffer.
            for (auto& buffer : local_buffers)
                buffer.clear();

            #pragma omp parallel
            {
                // Get the ID of the current OpenMP thread.
                int tid = omp_get_thread_num();

                // Each thread writes only to its own local buffer.
                auto& local_next = local_buffers[tid];

                // Guided scheduling assigns chunks of frontier work.
                // It can help balance workloads when vertices have
                // different numbers of outgoing edges.
                #pragma omp for schedule(guided, 32)
                for (long long i = 0;
                     i < static_cast<long long>(frontier.size());
                     ++i) {

                    int u = frontier[i];

                    // Visit all outgoing neighbors of the current vertex
                    // using its range in the CSR arrays.
                    for (size_t j = offsets[u];
                         j < offsets[u + 1]; ++j) {

                        int v = neighbors[j];
                        int expected = -1;

                        // Atomic compare-and-swap ensures that only one
                        // thread can mark this vertex as newly discovered.
                        bool discovered =
                            __atomic_compare_exchange_n(
                                &distance[v],
                                &expected,
                                level + 1,
                                false,
                                __ATOMIC_RELAXED,
                                __ATOMIC_RELAXED
                            );

                        // Only the thread that discovers the vertex
                        // records its parent and adds it to its local buffer.
                        if (discovered) {
                            parent[v] = u;
                            local_next.push_back(v);
                        }
                    }
                }
            }

            // All threads have completed the current level.
            // Calculate how many new vertices were discovered.
            size_t total_new = 0;

            for (const auto& buffer : local_buffers)
                total_new += buffer.size();

            // No new discoveries means BFS is complete.
            if (total_new == 0)
                break;

            // Create the next frontier and reserve enough space in advance.
            vector<int> next_frontier;
            next_frontier.reserve(total_new);

            // Merge thread-local buffers after parallel processing.
            // This avoids using a critical section for every insertion.
            for (const auto& buffer : local_buffers) {
                next_frontier.insert(
                    next_frontier.end(),
                    buffer.begin(),
                    buffer.end()
                );
            }

            // Replace the current frontier with the newly discovered vertices.
            frontier.swap(next_frontier);

            // Move to the next BFS level.
            ++level;
        }

        // Stop timing after BFS traversal is complete.
        auto end = chrono::steady_clock::now();

        double time_ms =
            chrono::duration<double, milli>(end - start).count();

        // Count all vertices that were reached from the source.
        int reachable = count_if(
            distance.begin(), distance.end(),
            [](int d) { return d != -1; }
        );

        // Display graph and execution information.
        cout << "Total nodes: " << n << '\n';
        cout << "Total edges: " << m << '\n';
        cout << "Reachable nodes: " << reachable << '\n';
        cout << "OpenMP threads: " << threads << '\n';

        // Check whether the target was reached.
        if (distance[target] == -1) {
            cout << "Target is unreachable.\n";
        } else {
            cout << "Shortest distance: "
                 << distance[target] << '\n';

            // Reconstruct the shortest path by following parent pointers.
            vector<int> path;

            for (int v = target; v != -1; v = parent[v])
                path.push_back(v);

            // Reverse the path to display source-to-target order.
            reverse(path.begin(), path.end());

            cout << "Shortest path: ";

            for (size_t i = 0; i < path.size(); ++i) {
                if (i) cout << " -> ";
                cout << path[i];
            }

            cout << '\n';
        }

        // Display BFS execution time in milliseconds.
        cout << fixed << setprecision(6);
        cout << "BFS execution time: "
             << time_ms << " ms\n";

    } catch (const exception& e) {
        // Display errors such as invalid input or file-opening failure.
        cerr << "Error: " << e.what() << '\n';
        return 1;
    }

    return 0;
}
