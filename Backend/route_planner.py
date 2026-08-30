"""
Core Cool Route Planner logic.

Flow:
1. For every node in the road graph, fetch a temperature reading from
   FortyGuard (or mock client) and store it on the node.
2. For every edge, compute a "cool_cost" = distance + heat_penalty.
   Hotter streets get a higher cost, so the shortest-path algorithm
   naturally avoids them when possible.
3. Run Dijkstra (via networkx) twice:
     - weight="length"    -> the normal SHORTEST route
     - weight="cool_cost" -> our COOLEST route
4. Return both routes plus comparison stats (distance, avg temperature).
"""

import networkx as nx


def annotate_temperatures(G, client, sample_every: int = 1):
    """
    Fetches temperature for all nodes and stores it as G.nodes[n]['temp_c'].

    In mock mode this queries each point individually (cheap, synthetic).
    In real API mode this makes ONE request covering the whole graph's
    bounding area (via get_temperatures_for_nodes), which is both faster
    and far more credit-efficient than querying node-by-node.
    """
    nodes = list(G.nodes)
    node_latlons = [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in nodes]

    results = client.get_temperatures_for_nodes(node_latlons)

    for n, latlon in zip(nodes, node_latlons):
        r = results[latlon]
        G.nodes[n]["temp_c"] = r["temperature_c"]
        G.nodes[n]["risk_level"] = r["risk_level"]

    return G

def compute_cool_costs(G, heat_weight: float = 15.0):
    """
    heat_weight controls how strongly heat is penalized relative to distance.
    Higher heat_weight = the planner is willing to walk further to stay cooler.

    Temperatures are min-max normalized across the whole graph so that even
    small real-world temperature differences (e.g. 39.6C vs 39.7C) still
    produce a clear, visible route preference.
    """
    all_temps = [G.nodes[n].get("temp_c", 30) for n in G.nodes]
    min_t, max_t = min(all_temps), max(all_temps)
    temp_range = max_t - min_t if max_t > min_t else 1.0

    for u, v, data in G.edges(data=True):
        length_m = data.get("length", 1.0)
        avg_temp = (G.nodes[u].get("temp_c", 30) + G.nodes[v].get("temp_c", 30)) / 2
        normalized_heat = (avg_temp - min_t) / temp_range  # always 0.0 to 1.0
        heat_penalty = normalized_heat * heat_weight
        data["cool_cost"] = length_m + heat_penalty * (length_m / 50.0)
    return G


def plan_routes(G, source, target):
    """Returns dict with both routes and comparison stats."""
    shortest_path = nx.shortest_path(G, source, target, weight="length")
    coolest_path = nx.shortest_path(G, source, target, weight="cool_cost")

    def route_stats(path):
        dist = sum(G[path[i]][path[i + 1]]["length"] for i in range(len(path) - 1))
        temps = [G.nodes[n].get("temp_c", 30) for n in path]
        avg_temp = sum(temps) / len(temps)
        max_temp = max(temps)
        coords = [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in path]
        return {
            "path_nodes": path,
            "coordinates": coords,
            "distance_m": round(dist, 1),
            "avg_temp_c": round(avg_temp, 1),
            "max_temp_c": round(max_temp, 1),
        }

    shortest_stats = route_stats(shortest_path)
    coolest_stats = route_stats(coolest_path)

    return {
        "shortest_route": shortest_stats,
        "coolest_route": coolest_stats,
        "comparison": {
            "extra_distance_m": round(
                coolest_stats["distance_m"] - shortest_stats["distance_m"], 1
            ),
            "temp_reduction_c": round(
                shortest_stats["avg_temp_c"] - coolest_stats["avg_temp_c"], 1
            ),
        },
    }
