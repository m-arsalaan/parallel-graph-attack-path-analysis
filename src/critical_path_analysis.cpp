#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace std;

struct BFSResult {
    size_t reachable = 0;
    bool target_reachable = false;
    int target_distance = -1;
};

int main(int argc, char* argv[]) {
    try {
        if (argc != 4) {
            cerr << "Usage: " << argv[0]
                 << " <graph.csv> <source> <target>\n";
            return 1;
        }

        const int source = stoi(argv[2]);
        const int target = stoi(argv[3]);

        ifstream file(argv[1]);
        if (!file)
            throw runtime_error("Cannot open graph file.");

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

        const int n = max_node + 1;

        if (n <= 0 || source < 0 || target < 0 ||
            source >= n || target >= n)
            throw runtime_error("Invalid graph/source/target.");

        const size_t m = edges.size();

        vector<size_t> offsets(static_cast<size_t>(n) + 1, 0);

        for (const auto& edge : edges)
            ++offsets[static_cast<size_t>(edge.first) + 1];

        for (int i = 1; i <= n; ++i)
            offsets[i] += offsets[i - 1];

        vector<int> neighbors(m);
        vector<size_t> cursor = offsets;

        for (const auto& edge : edges)
            neighbors[cursor[edge.first]++] = edge.second;

        vector<pair<int, int>>().swap(edges);
        vector<size_t>().swap(cursor);

        vector<uint32_t> seen(n, 0);
        vector<int> depth(n, -1);
        vector<int> parent(n, -1);
        vector<int> queue;
        queue.reserve(n);

        uint32_t stamp = 0;

        auto run_bfs = [&](int blocked_node, int blocked_u,
                           int blocked_v, bool save_parent) -> BFSResult {

            ++stamp;

            if (stamp == 0) {
                fill(seen.begin(), seen.end(), 0);
                stamp = 1;
            }

            queue.clear();
            queue.push_back(source);

            seen[source] = stamp;
            depth[source] = 0;

            if (save_parent)
                parent[source] = -1;

            BFSResult result;
            result.reachable = 1;
            result.target_reachable = (source == target);
            result.target_distance = (source == target) ? 0 : -1;

            for (size_t head = 0; head < queue.size(); ++head) {
                const int u = queue[head];

                if (u == blocked_node)
                    continue;

                for (size_t j = offsets[u]; j < offsets[u + 1]; ++j) {
                    const int v = neighbors[j];

                    if (v == blocked_node)
                        continue;

                    if (u == blocked_u && v == blocked_v)
                        continue;

                    if (seen[v] == stamp)
                        continue;

                    seen[v] = stamp;
                    depth[v] = depth[u] + 1;

                    if (save_parent)
                        parent[v] = u;

                    queue.push_back(v);
                    ++result.reachable;

                    if (v == target) {
                        result.target_reachable = true;
                        result.target_distance = depth[v];
                    }
                }
            }

            return result;
        };

        const auto start = chrono::steady_clock::now();

        const BFSResult baseline =
            run_bfs(-1, -1, -1, true);

        cout << "Total nodes: " << n << '\n';
        cout << "Total edges: " << m << '\n';
        cout << "Baseline reachable nodes: "
             << baseline.reachable << '\n';

        if (!baseline.target_reachable) {
            cout << "Target is unreachable; critical-path analysis "
                    "cannot proceed.\n";
            return 0;
        }

        vector<int> path;

        for (int v = target; v != -1; v = parent[v])
            path.push_back(v);

        reverse(path.begin(), path.end());

        cout << "Shortest distance: "
             << baseline.target_distance << '\n';

        cout << "Shortest path: ";

        for (size_t i = 0; i < path.size(); ++i) {
            if (i) cout << " -> ";
            cout << path[i];
        }

        cout << "\n\nCRITICAL-NODE ANALYSIS\n";

        size_t critical_nodes = 0;
        size_t disrupting_nodes = 0;
        size_t unchanged_nodes = 0;

        if (path.size() <= 2)
            cout << "No intermediate nodes on the selected shortest path.\n";

        for (size_t i = 1; i + 1 < path.size(); ++i) {
            const int candidate = path[i];

            const BFSResult test =
                run_bfs(candidate, -1, -1, false);

            const size_t affected =
                baseline.reachable - test.reachable;

            const bool critical = !test.target_reachable;

            const bool disrupting =
                test.target_reachable &&
                test.target_distance > baseline.target_distance;

            const char* classification;

            if (critical) {
                ++critical_nodes;
                classification = "TARGET-CRITICAL";
            } else if (disrupting) {
                ++disrupting_nodes;
                classification = "PATH-DISRUPTING";
            } else {
                ++unchanged_nodes;
                classification = "NOT PATH-CRITICAL";
            }

            cout << "Node " << candidate << ": "
                 << classification
                 << ", shortest distance=" << test.target_distance
                 << ", reachable nodes=" << test.reachable
                 << ", affected nodes=" << affected << '\n';
        }

        cout << "Target-critical nodes: "
             << critical_nodes << '\n';

        cout << "Path-disrupting nodes: "
             << disrupting_nodes << '\n';

        cout << "Unchanged nodes: "
             << unchanged_nodes << '\n';

        cout << "\nCRITICAL-EDGE ANALYSIS\n";

        size_t critical_edges = 0;
        size_t disrupting_edges = 0;
        size_t unchanged_edges = 0;

        for (size_t i = 0; i + 1 < path.size(); ++i) {
            const int u = path[i];
            const int v = path[i + 1];

            const BFSResult test =
                run_bfs(-1, u, v, false);

            const size_t affected =
                baseline.reachable - test.reachable;

            const bool critical = !test.target_reachable;

            const bool disrupting =
                test.target_reachable &&
                test.target_distance > baseline.target_distance;

            const char* classification;

            if (critical) {
                ++critical_edges;
                classification = "TARGET-CRITICAL";
            } else if (disrupting) {
                ++disrupting_edges;
                classification = "PATH-DISRUPTING";
            } else {
                ++unchanged_edges;
                classification = "NOT PATH-CRITICAL";
            }

            cout << "Edge " << u << " -> " << v << ": "
                 << classification
                 << ", shortest distance=" << test.target_distance
                 << ", reachable nodes=" << test.reachable
                 << ", affected nodes=" << affected << '\n';
        }

        cout << "Target-critical edges: "
             << critical_edges << '\n';

        cout << "Path-disrupting edges: "
             << disrupting_edges << '\n';

        cout << "Unchanged edges: "
             << unchanged_edges << '\n';

        const auto end = chrono::steady_clock::now();

        const double time_ms =
            chrono::duration<double, milli>(end - start).count();

        cout << fixed << setprecision(3);
        cout << "Total analysis time: "
             << time_ms << " ms\n";

    } catch (const exception& e) {
        cerr << "Error: " << e.what() << '\n';
        return 1;
    }

    return 0;
}
