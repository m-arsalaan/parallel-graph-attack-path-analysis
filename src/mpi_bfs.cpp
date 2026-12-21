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

    // Initialize the MPI environment.
    MPI_Init(&argc, &argv);

    int rank, size;

    // Get this process's rank and the total number of MPI processes.
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    try {
        // Expected arguments: graph file, source node and target node.
        if (argc != 4)
            throw runtime_error("Usage: mpi_bfs <graph.csv> <source> <target>");

        int source = stoi(argv[2]);
        int target = stoi(argv[3]);

        // Every MPI process reads the input graph file.
        ifstream file(argv[1]);
        if (!file)
            throw runtime_error("Cannot open graph file.");

        string line;
        if (!getline(file, line))
            throw runtime_error("Empty graph file.");

        // Store only the edges assigned to this process.
        // Ownership is determined by: source node ID % number of processes.
        vector<pair<int, int>> owned_edges;
        int local_max = -1;

        while (getline(file, line)) {
            if (line.empty()) continue;

            // Read the two node IDs from each CSV row.
            size_t comma = line.find(',');
            if (comma == string::npos)
                throw runtime_error("Invalid CSV row.");

            int u = stoi(line.substr(0, comma));
            int v = stoi(line.substr(comma + 1));

            if (u < 0 || v < 0)
                throw runtime_error("Negative node ID.");

            // Track the largest node ID seen by this process.
            local_max = max(local_max, max(u, v));

            // Cyclic partitioning: each process owns selected source vertices.
            if (u % size == rank)
                owned_edges.emplace_back(u, v);
        }

        // Find the maximum node ID across all MPI processes.
        int max_node = -1;
        MPI_Allreduce(&local_max, &max_node, 1, MPI_INT,
                      MPI_MAX, MPI_COMM_WORLD);

        int n = max_node + 1;

        // Validate the graph and the requested source and target.
        if (n == 0 || source < 0 || target < 0 ||
            source >= n || target >= n)
            throw runtime_error("Invalid source, target or graph.");

        // Calculate how many vertices are owned by this process.
        int local_n = rank < n ? (n - 1 - rank) / size + 1 : 0;

        // Build a local adjacency list containing only owned vertices.
        vector<vector<int>> graph(local_n);

        for (auto [u, v] : owned_edges)
            graph[u / size].push_back(v);

        // Calculate the total number of edges across all processes.
        long long local_edges = owned_edges.size();
        long long total_edges = 0;

        MPI_Allreduce(&local_edges, &total_edges, 1,
                      MPI_LONG_LONG_INT, MPI_SUM, MPI_COMM_WORLD);

        // Release the temporary edge list after building the graph.
        vector<pair<int, int>>().swap(owned_edges);

        // Each process stores distances and parents for its own vertices.
        // -1 means that a vertex has not been discovered yet.
        vector<int> distance(local_n, -1);
        vector<int> parent(local_n, -1);

        // Frontier contains the vertices to explore at the current BFS level.
        vector<int> frontier;

        // Only the process that owns the source initializes it.
        if (source % size == rank) {
            distance[source / size] = 0;
            frontier.push_back(source);
        }

        // Synchronize all processes before starting the BFS timer.
        MPI_Barrier(MPI_COMM_WORLD);
        double start = MPI_Wtime();

        int level = 0;

        // Continue BFS until no process discovers any new vertices.
        while (true) {
            vector<int> next_frontier;

            // Separate outgoing message buffers for each destination process.
            vector<vector<int>> outgoing(size);

            // Explore the vertices currently assigned to this process.
            for (int u : frontier) {
                // Visit all outgoing neighbors of the current vertex.
                for (int v : graph[u / size]) {

                    // Find which process owns the neighbor.
                    int owner = v % size;

                    if (owner == rank) {
                        // Neighbor belongs to this process: process it locally.
                        int index = v / size;

                        // Visit each vertex only once.
                        if (distance[index] == -1) {
                            distance[index] = level + 1;
                            parent[index] = u;
                            next_frontier.push_back(v);
                        }
                    } else {
                        // Neighbor belongs to another process.
                        // Send both the discovered vertex and its parent.
                        outgoing[owner].push_back(v);
                        outgoing[owner].push_back(u);
                    }
                }
            }

            // Prepare arrays for exchanging message sizes and data positions.
            vector<int> send_counts(size, 0), recv_counts(size, 0);
            vector<int> send_displs(size, 0), recv_displs(size, 0);

            // Count the number of integers that will be sent to each process.
            for (int p = 0; p < size; ++p)
                send_counts[p] = outgoing[p].size();

            // Exchange message sizes so every process knows what it will receive.
            MPI_Alltoall(send_counts.data(), 1, MPI_INT,
                         recv_counts.data(), 1, MPI_INT,
                         MPI_COMM_WORLD);

            // Calculate starting positions of each process's data in the buffers.
            for (int p = 1; p < size; ++p) {
                send_displs[p] = send_displs[p - 1] + send_counts[p - 1];
                recv_displs[p] = recv_displs[p - 1] + recv_counts[p - 1];
            }

            // Calculate total numbers of integers to send and receive.
            int send_total = accumulate(send_counts.begin(),
                                        send_counts.end(), 0);
            int recv_total = accumulate(recv_counts.begin(),
                                        recv_counts.end(), 0);

            // Combine all destination buffers into one send buffer.
            vector<int> send_buffer;
            send_buffer.reserve(send_total);

            for (const auto& buffer : outgoing)
                send_buffer.insert(send_buffer.end(),
                                   buffer.begin(), buffer.end());

            // Allocate space for incoming vertex-parent pairs.
            vector<int> recv_buffer(recv_total);
            int dummy = 0;

            // Exchange variable-sized data between all MPI processes.
            // Each discovered vertex is sent together with its parent.
            MPI_Alltoallv(
                send_buffer.empty() ? &dummy : send_buffer.data(),
                send_counts.data(), send_displs.data(), MPI_INT,
                recv_buffer.empty() ? &dummy : recv_buffer.data(),
                recv_counts.data(), recv_displs.data(), MPI_INT,
                MPI_COMM_WORLD
            );

            // Process discoveries received from other processes.
            for (int i = 0; i < recv_total; i += 2) {
                int v = recv_buffer[i];
                int u = recv_buffer[i + 1];
                int index = v / size;

                // Accept the vertex only if it has not already been visited.
                if (distance[index] == -1) {
                    distance[index] = level + 1;
                    parent[index] = u;
                    next_frontier.push_back(v);
                }
            }

            // Check whether any process discovered new vertices.
            int local_new = next_frontier.size();
            int global_new = 0;

            // Sum discoveries from all processes.
            MPI_Allreduce(&local_new, &global_new, 1, MPI_INT,
                          MPI_SUM, MPI_COMM_WORLD);

            // If no new vertices were found globally, BFS is complete.
            if (global_new == 0)
                break;

            // Move to the next BFS level.
            frontier.swap(next_frontier);
            ++level;
        }

        // Calculate the elapsed BFS time on this process.
        double elapsed_ms = (MPI_Wtime() - start) * 1000.0;
        double bfs_ms = 0.0;

        // Use the maximum time because the slowest process determines
        // when the distributed BFS operation is fully completed.
        MPI_Reduce(&elapsed_ms, &bfs_ms, 1, MPI_DOUBLE,
                   MPI_MAX, 0, MPI_COMM_WORLD);

        // Count how many vertices were reached by this process.
        int local_reachable = count_if(
            distance.begin(), distance.end(),
            [](int d) { return d != -1; }
        );

        // Add reachable vertex counts from all processes.
        int reachable = 0;
        MPI_Reduce(&local_reachable, &reachable, 1, MPI_INT,
                   MPI_SUM, 0, MPI_COMM_WORLD);

        // Identify the process that owns the target vertex.
        int target_owner = target % size;
        int target_distance = -1;

        // The target owner reads its locally stored distance.
        if (rank == target_owner)
            target_distance = distance[target / size];

        // Share the target distance with all processes.
        MPI_Bcast(&target_distance, 1, MPI_INT,
                  target_owner, MPI_COMM_WORLD);

        // Reconstruct one shortest path using the distributed parent arrays.
        vector<int> path;

        if (target_distance != -1) {
            int current = target;

            // Follow parent pointers backward from target to source.
            while (current != -1) {
                path.push_back(current);

                // Find the process that owns the current vertex.
                int owner = current % size;
                int previous = -1;

                // Only the owning process can access this vertex's parent.
                if (rank == owner)
                    previous = parent[current / size];

                // Broadcast the predecessor so all processes follow
                // the same path reconstruction sequence.
                MPI_Bcast(&previous, 1, MPI_INT,
                          owner, MPI_COMM_WORLD);

                current = previous;
            }

            // Reverse the path to display it from source to target.
            reverse(path.begin(), path.end());
        }

        // Only process 0 displays the final results.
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
        // Report the error and stop all MPI processes.
        cerr << "Rank " << rank << ": " << e.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }

    // Shut down the MPI environment.
    MPI_Finalize();
    return 0;
}
