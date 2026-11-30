#include <mpi.h>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using namespace std;

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    try {
        if (argc != 4)
            throw runtime_error("Usage: mpi_bfs <graph.csv> <source> <target>");

        int source = stoi(argv[2]);
        int target = stoi(argv[3]);

        ifstream file(argv[1]);
        if (!file)
            throw runtime_error("Cannot open graph file.");

        string line;
        if (!getline(file, line))
            throw runtime_error("Empty graph file.");

        // Each rank stores only edges owned by its partition.
        vector<pair<int, int>> owned_edges;
        int local_max = -1;

        while (getline(file, line)) {
            if (line.empty()) continue;

            size_t comma = line.find(',');
            if (comma == string::npos)
                throw runtime_error("Invalid CSV row.");

            int u = stoi(line.substr(0, comma));
            int v = stoi(line.substr(comma + 1));

            if (u < 0 || v < 0)
                throw runtime_error("Negative node ID.");

            local_max = max(local_max, max(u, v));

            if (u % size == rank)
                owned_edges.emplace_back(u, v);
        }

        int max_node = -1;
        MPI_Allreduce(&local_max, &max_node, 1, MPI_INT,
                      MPI_MAX, MPI_COMM_WORLD);

        int n = max_node + 1;
        if (n == 0 || source < 0 || target < 0 ||
            source >= n || target >= n)
            throw runtime_error("Invalid source, target or graph.");

        int local_n = rank < n ? (n - 1 - rank) / size + 1 : 0;

        vector<vector<int>> graph(local_n);

        for (auto [u, v] : owned_edges)
            graph[u / size].push_back(v);

        long long local_edges = owned_edges.size();
        long long total_edges = 0;

        MPI_Allreduce(&local_edges, &total_edges, 1,
                      MPI_LONG_LONG_INT, MPI_SUM, MPI_COMM_WORLD);

        vector<pair<int, int>>().swap(owned_edges);

        vector<int> distance(local_n, -1);
        vector<int> parent(local_n, -1);
        vector<int> frontier;

        if (source % size == rank) {
            distance[source / size] = 0;
            frontier.push_back(source);
        }

        MPI_Barrier(MPI_COMM_WORLD);
        double start = MPI_Wtime();

        int level = 0;

        while (true) {
            vector<int> next_frontier;
            vector<vector<int>> outgoing(size);

            // Explore nodes owned by this MPI process.
            for (int u : frontier) {
                for (int v : graph[u / size]) {
                    int owner = v % size;

                    if (owner == rank) {
                        int index = v / size;

                        if (distance[index] == -1) {
                            distance[index] = level + 1;
                            parent[index] = u;
                            next_frontier.push_back(v);
                        }
                    } else {
                        // Send vertex and predecessor to its owner.
                        outgoing[owner].push_back(v);
                        outgoing[owner].push_back(u);
                    }
                }
            }

            // Exchange message sizes.
            vector<int> send_counts(size, 0), recv_counts(size, 0);
            vector<int> send_displs(size, 0), recv_displs(size, 0);

            for (int p = 0; p < size; ++p)
                send_counts[p] = outgoing[p].size();

            MPI_Alltoall(send_counts.data(), 1, MPI_INT,
                         recv_counts.data(), 1, MPI_INT,
                         MPI_COMM_WORLD);

            for (int p = 1; p < size; ++p) {
                send_displs[p] = send_displs[p - 1] + send_counts[p - 1];
                recv_displs[p] = recv_displs[p - 1] + recv_counts[p - 1];
            }

            int send_total = accumulate(send_counts.begin(),
                                        send_counts.end(), 0);
            int recv_total = accumulate(recv_counts.begin(),
                                        recv_counts.end(), 0);

            vector<int> send_buffer;
            send_buffer.reserve(send_total);

            for (const auto& buffer : outgoing)
                send_buffer.insert(send_buffer.end(),
                                   buffer.begin(), buffer.end());

            vector<int> recv_buffer(recv_total);
            int dummy = 0;

            MPI_Alltoallv(
                send_buffer.empty() ? &dummy : send_buffer.data(),
                send_counts.data(), send_displs.data(), MPI_INT,
                recv_buffer.empty() ? &dummy : recv_buffer.data(),
                recv_counts.data(), recv_displs.data(), MPI_INT,
                MPI_COMM_WORLD
            );

            // Process discoveries received from other ranks.
            for (int i = 0; i < recv_total; i += 2) {
                int v = recv_buffer[i];
                int u = recv_buffer[i + 1];
                int index = v / size;

                if (distance[index] == -1) {
                    distance[index] = level + 1;
                    parent[index] = u;
                    next_frontier.push_back(v);
                }
            }

            int local_new = next_frontier.size();
            int global_new = 0;

            MPI_Allreduce(&local_new, &global_new, 1, MPI_INT,
                          MPI_SUM, MPI_COMM_WORLD);

            if (global_new == 0)
                break;

            frontier.swap(next_frontier);
            ++level;
        }

        double elapsed_ms = (MPI_Wtime() - start) * 1000.0;
        double bfs_ms = 0.0;

        // Report the slowest rank's traversal time.
        MPI_Reduce(&elapsed_ms, &bfs_ms, 1, MPI_DOUBLE,
                   MPI_MAX, 0, MPI_COMM_WORLD);

        int local_reachable = count_if(
            distance.begin(), distance.end(),
            [](int d) { return d != -1; }
        );

        int reachable = 0;
        MPI_Reduce(&local_reachable, &reachable, 1, MPI_INT,
                   MPI_SUM, 0, MPI_COMM_WORLD);

        int target_owner = target % size;
        int target_distance = -1;

        if (rank == target_owner)
            target_distance = distance[target / size];

        MPI_Bcast(&target_distance, 1, MPI_INT,
                  target_owner, MPI_COMM_WORLD);

        // Reconstruct one shortest path using distributed parents.
        vector<int> path;

        if (target_distance != -1) {
            int current = target;

            while (current != -1) {
                path.push_back(current);

                int owner = current % size;
                int previous = -1;

                if (rank == owner)
                    previous = parent[current / size];

                MPI_Bcast(&previous, 1, MPI_INT,
                          owner, MPI_COMM_WORLD);

                current = previous;
            }

            reverse(path.begin(), path.end());
        }

        if (rank == 0) {
            cout << "Total nodes: " << n << '\n';
            cout << "Total edges: " << total_edges << '\n';
            cout << "Reachable nodes: " << reachable << '\n';
            cout << "MPI processes: " << size << '\n';

            if (target_distance == -1) {
                cout << "Target is unreachable.\n";
            } else {
                cout << "Shortest distance: " << target_distance << '\n';
                cout << "Shortest path: ";

                for (size_t i = 0; i < path.size(); ++i) {
                    if (i) cout << " -> ";
                    cout << path[i];
                }
                cout << '\n';
            }

            cout << fixed << setprecision(6);
            cout << "BFS execution time: " << bfs_ms << " ms\n";
        }

    } catch (const exception& e) {
        cerr << "Rank " << rank << ": " << e.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }

    MPI_Finalize();
    return 0;
}
