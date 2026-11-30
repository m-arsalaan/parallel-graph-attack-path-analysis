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
        if (argc != 4) {
            cerr << "Usage: " << argv[0]
                 << " <graph.csv> <source> <target>\n";
            return 1;
        }

        ifstream file(argv[1]);
        if (!file)
            throw runtime_error("Cannot open graph file.");

        int source = stoi(argv[2]);
        int target = stoi(argv[3]);

        string line;
        if (!getline(file, line))
            throw runtime_error("Empty graph file.");

        vector<pair<int, int>> edges;
        int max_node = -1;

        while (getline(file, line)) {
            if (line.empty()) continue;

            size_t comma = line.find(',');
            if (comma == string::npos)
                throw runtime_error("Invalid CSV row.");

            int u = stoi(line.substr(0, comma));
            int v = stoi(line.substr(comma + 1));

            if (u < 0 || v < 0)
                throw runtime_error("Negative node ID.");

            edges.emplace_back(u, v);
            max_node = max(max_node, max(u, v));
        }

        int n = max_node + 1;

        if (n == 0 || source < 0 || target < 0 ||
            source >= n || target >= n)
            throw runtime_error("Invalid graph/source/target.");

        size_t m = edges.size();

        // Construct Compressed Sparse Row (CSR) graph.
        vector<size_t> offsets(n + 1, 0);

        for (const auto& edge : edges)
            ++offsets[edge.first + 1];

        for (int i = 1; i <= n; ++i)
            offsets[i] += offsets[i - 1];

        vector<int> neighbors(m);
        vector<size_t> position = offsets;

        for (const auto& edge : edges)
            neighbors[position[edge.first]++] = edge.second;

        // Release temporary edge storage.
        vector<pair<int, int>>().swap(edges);
        vector<size_t>().swap(position);

        vector<int> distance(n, -1);
        vector<int> parent(n, -1);

        vector<int> frontier = {source};
        distance[source] = 0;

        omp_set_dynamic(0);
        int threads = omp_get_max_threads();

        // Persistent buffers: one buffer per OpenMP thread.
        vector<vector<int>> local_buffers(threads);

        int level = 0;

        auto start = chrono::steady_clock::now();

        while (!frontier.empty()) {
            for (auto& buffer : local_buffers)
                buffer.clear();

            #pragma omp parallel
            {
                int tid = omp_get_thread_num();
                auto& local_next = local_buffers[tid];

                // Guided scheduling distributes uneven workloads.
                #pragma omp for schedule(guided, 32)
                for (long long i = 0;
                     i < static_cast<long long>(frontier.size());
                     ++i) {

                    int u = frontier[i];

                    for (size_t j = offsets[u];
                         j < offsets[u + 1]; ++j) {

                        int v = neighbors[j];
                        int expected = -1;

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
            }

            // Merge after parallel work, without a critical section.
            size_t total_new = 0;

            for (const auto& buffer : local_buffers)
                total_new += buffer.size();

            if (total_new == 0)
                break;

            vector<int> next_frontier;
            next_frontier.reserve(total_new);

            for (const auto& buffer : local_buffers) {
                next_frontier.insert(
                    next_frontier.end(),
                    buffer.begin(),
                    buffer.end()
                );
            }

            frontier.swap(next_frontier);
            ++level;
        }

        auto end = chrono::steady_clock::now();

        double time_ms =
            chrono::duration<double, milli>(end - start).count();

        int reachable = count_if(
            distance.begin(), distance.end(),
            [](int d) { return d != -1; }
        );

        cout << "Total nodes: " << n << '\n';
        cout << "Total edges: " << m << '\n';
        cout << "Reachable nodes: " << reachable << '\n';
        cout << "OpenMP threads: " << threads << '\n';

        if (distance[target] == -1) {
            cout << "Target is unreachable.\n";
        } else {
            cout << "Shortest distance: "
                 << distance[target] << '\n';

            vector<int> path;

            for (int v = target; v != -1; v = parent[v])
                path.push_back(v);

            reverse(path.begin(), path.end());

            cout << "Shortest path: ";

            for (size_t i = 0; i < path.size(); ++i) {
                if (i) cout << " -> ";
                cout << path[i];
            }

            cout << '\n';
        }

        cout << fixed << setprecision(6);
        cout << "BFS execution time: "
             << time_ms << " ms\n";

    } catch (const exception& e) {
        cerr << "Error: " << e.what() << '\n';
        return 1;
    }

    return 0;
}
