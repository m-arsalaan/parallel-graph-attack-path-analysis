
#include <mpi.h>
#include <omp.h>

#include <algorithm>
#include <atomic>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;

int main(int argc, char* argv[]) {
    int provided;

    MPI_Init_thread(
        &argc,
        &argv,
        MPI_THREAD_FUNNELED,
        &provided
    );

    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    try {
        if (provided < MPI_THREAD_FUNNELED) {
            throw runtime_error(
                "MPI does not support MPI_THREAD_FUNNELED"
            );
        }

        if (argc != 4) {
            if (rank == 0) {
                cerr << "Usage: hybrid_bfs <graph.csv> <source> <target>\n";
            }

            MPI_Finalize();
            return 1;
        }

        string filename = argv[1];
        int source = stoi(argv[2]);
        int target = stoi(argv[3]);

        if (source < 0 || target < 0) {
            throw runtime_error("Source and target must be non-negative");
        }

        vector<pair<int, int>> edges;
        int max_node = -1;

        ifstream file(filename);

        if (!file.is_open()) {
            throw runtime_error("Could not open graph file: " + filename);
        }

        string line;
        getline(file, line);

        while (getline(file, line)) {
            if (line.empty()) {
                continue;
            }

            stringstream ss(line);
            string first, second;

            if (!getline(ss, first, ',') ||
                !getline(ss, second, ',')) {
                continue;
            }

            int u = stoi(first);
            int v = stoi(second);

            if (u < 0 || v < 0) {
                throw runtime_error("Negative node ID found");
            }

            max_node = max(max_node, max(u, v));

            if (u % size == rank) {
                edges.push_back({u, v});
            }
        }

        int global_max_node;
        MPI_Allreduce(
            &max_node,
            &global_max_node,
            1,
            MPI_INT,
            MPI_MAX,
            MPI_COMM_WORLD
        );

        if (global_max_node < 0) {
            throw runtime_error("Graph contains no valid edges");
        }

        int n = global_max_node + 1;

        if (source >= n || target >= n) {
            throw runtime_error("Source or target is outside the graph");
        }

        int local_n = rank < n
            ? (n - 1 - rank) / size + 1
            : 0;

        vector<size_t> offsets(local_n + 1, 0);

        for (const auto& edge : edges) {
            int local_u = edge.first / size;
            offsets[local_u + 1]++;
        }

        for (int i = 1; i <= local_n; i++) {
            offsets[i] += offsets[i - 1];
        }

        vector<int> neighbors(edges.size());
        vector<size_t> cursor = offsets;

        for (const auto& edge : edges) {
            int local_u = edge.first / size;
            neighbors[cursor[local_u]++] = edge.second;
        }

        long long local_edges = static_cast<long long>(edges.size());
        long long total_edges = 0;

        MPI_Allreduce(
            &local_edges,
            &total_edges,
            1,
            MPI_LONG_LONG,
            MPI_SUM,
            MPI_COMM_WORLD
        );

        vector<int> distance(local_n, -1);
        vector<int> parent(local_n, -1);
        vector<int> frontier;

        if (source % size == rank) {
            int local_source = source / size;
            distance[local_source] = 0;
            frontier.push_back(source);
        }

        omp_set_dynamic(0);

        int threads = omp_get_max_threads();

        MPI_Barrier(MPI_COMM_WORLD);
        double start_time = MPI_Wtime();

        int level = 0;

        while (true) {
            vector<vector<vector<int>>> remote_buffers(
                threads,
                vector<vector<int>>(size)
            );

            vector<int> next_frontier;

            #pragma omp parallel
            {
                int tid = omp_get_thread_num();

                #pragma omp for schedule(guided, 32)
                for (int i = 0; i < static_cast<int>(frontier.size()); i++) {
                    int u = frontier[i];
                    int local_u = u / size;

                    for (size_t j = offsets[local_u];
                         j < offsets[local_u + 1]; j++) {

                        int v = neighbors[j];
                        int owner = v % size;

                        if (owner == rank) {
                            int local_v = v / size;
                            int expected = -1;

                            if (__atomic_compare_exchange_n(
                                    &distance[local_v],
                                    &expected,
                                    level + 1,
                                    false,
                                    __ATOMIC_RELAXED,
                                    __ATOMIC_RELAXED)) {

                                parent[local_v] = u;
                                remote_buffers[tid][rank].push_back(v);
                            }
                        }
                        else {
                            remote_buffers[tid][owner].push_back(v);
                            remote_buffers[tid][owner].push_back(u);
                        }
                    }
                }
            }

            for (int t = 0; t < threads; t++) {
                next_frontier.insert(
                    next_frontier.end(),
                    remote_buffers[t][rank].begin(),
                    remote_buffers[t][rank].end()
                );
            }

            vector<int> send_counts(size, 0);
            vector<int> recv_counts(size, 0);

            for (int t = 0; t < threads; t++) {
                for (int p = 0; p < size; p++) {
                    if (p != rank) {
                        send_counts[p] +=
                            static_cast<int>(remote_buffers[t][p].size());
                    }
                }
            }

            MPI_Alltoall(
                send_counts.data(),
                1,
                MPI_INT,
                recv_counts.data(),
                1,
                MPI_INT,
                MPI_COMM_WORLD
            );

            vector<int> send_displs(size, 0);
            vector<int> recv_displs(size, 0);

            for (int p = 1; p < size; p++) {
                send_displs[p] = send_displs[p - 1] + send_counts[p - 1];
                recv_displs[p] = recv_displs[p - 1] + recv_counts[p - 1];
            }

            int total_send = send_displs[size - 1] +
                             send_counts[size - 1];

            int total_recv = recv_displs[size - 1] +
                             recv_counts[size - 1];

            vector<int> send_data(total_send);
            vector<int> recv_data(total_recv);

            for (int p = 0; p < size; p++) {
                if (p == rank) {
                    continue;
                }

                int position = send_displs[p];

                for (int t = 0; t < threads; t++) {
                    const auto& buffer = remote_buffers[t][p];

                    copy(
                        buffer.begin(),
                        buffer.end(),
                        send_data.begin() + position
                    );

                    position += static_cast<int>(buffer.size());
                }
            }

            MPI_Alltoallv(
                send_data.data(),
                send_counts.data(),
                send_displs.data(),
                MPI_INT,
                recv_data.data(),
                recv_counts.data(),
                recv_displs.data(),
                MPI_INT,
                MPI_COMM_WORLD
            );

            for (int i = 0; i + 1 < total_recv; i += 2) {
                int v = recv_data[i];
                int u = recv_data[i + 1];

                int local_v = v / size;

                if (distance[local_v] == -1) {
                    distance[local_v] = level + 1;
                    parent[local_v] = u;
                    next_frontier.push_back(v);
                }
            }

            long long local_new = next_frontier.size();
            long long global_new = 0;

            MPI_Allreduce(
                &local_new,
                &global_new,
                1,
                MPI_LONG_LONG,
                MPI_SUM,
                MPI_COMM_WORLD
            );

            if (global_new == 0) {
                break;
            }

            frontier.swap(next_frontier);
            level++;
        }

        double local_time = MPI_Wtime() - start_time;
        double execution_time = 0.0;

        MPI_Reduce(
            &local_time,
            &execution_time,
            1,
            MPI_DOUBLE,
            MPI_MAX,
            0,
            MPI_COMM_WORLD
        );

        long long local_reachable = 0;

        for (int d : distance) {
            if (d != -1) {
                local_reachable++;
            }
        }

        long long reachable = 0;

        MPI_Reduce(
            &local_reachable,
            &reachable,
            1,
            MPI_LONG_LONG,
            MPI_SUM,
            0,
            MPI_COMM_WORLD
        );

        int target_distance = -1;
        int target_owner = target % size;

        if (rank == target_owner) {
            target_distance = distance[target / size];
        }

        MPI_Bcast(
            &target_distance,
            1,
            MPI_INT,
            target_owner,
            MPI_COMM_WORLD
        );

        vector<int> path;

        if (target_distance != -1) {
            int current = target;

            while (current != -1) {
                path.push_back(current);

                if (current == source) {
                    break;
                }

                int owner = current % size;
                int predecessor = -1;

                if (rank == owner) {
                    predecessor = parent[current / size];
                }

                MPI_Bcast(
                    &predecessor,
                    1,
                    MPI_INT,
                    owner,
                    MPI_COMM_WORLD
                );

                current = predecessor;
            }

            reverse(path.begin(), path.end());
        }

        if (rank == 0) {
            cout << "Total nodes: " << n << '\n';
            cout << "Total edges: " << total_edges << '\n';
            cout << "Reachable nodes: " << reachable << '\n';
            cout << "MPI processes: " << size << '\n';
            cout << "OpenMP threads per process: " << threads << '\n';
            cout << "Shortest distance: " << target_distance << '\n';

            if (target_distance != -1) {
                cout << "Shortest path: ";

                for (size_t i = 0; i < path.size(); i++) {
                    cout << path[i];

                    if (i + 1 < path.size()) {
                        cout << " -> ";
                    }
                }

                cout << '\n';
            }
            else {
                cout << "Shortest path: Not reachable\n";
            }

            cout << "BFS execution time: "
                 << execution_time * 1000.0 << " ms\n";
        }

        MPI_Finalize();
        return 0;
    }
    catch (const exception& e) {
        cerr << "Rank " << rank << ": " << e.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }
}
