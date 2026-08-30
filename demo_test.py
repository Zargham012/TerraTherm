"""
Run this to test the whole Cool Route Planner pipeline WITHOUT needing
internet or a real FortyGuard API key. It uses a synthetic street grid
and the FortyGuardClient's built-in mock mode.

Usage:
    python3 demo_test.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from fortyguard_client import FortyGuardClient
from graph_builder import build_synthetic_grid_graph
from route_planner import annotate_temperatures, compute_cool_costs, plan_routes
import config

import matplotlib.pyplot as plt


def main():
    # City center comes from backend/config.py — change CITY_CENTER_LAT/LON
    # there (and CITY_NAME) to test a different city; nothing else to touch.
    center_lat, center_lon = config.CITY_CENTER_LAT, config.CITY_CENTER_LON
    print(f"Using city: {config.CITY_NAME} ({center_lat}, {center_lon})")

    print("1) Building synthetic street grid...")
    G = build_synthetic_grid_graph(center_lat, center_lon, rows=24, cols=24, spacing_deg=0.0018)
    print(f"   -> {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    client = FortyGuardClient()  # uses config.py's FORTYGUARD_API_KEY if set, else mock mode
    print(f"2) Fetching temperature for each node ({'MOCK' if client.mock_mode else 'REAL API'} mode)...")
    G = annotate_temperatures(G, client)
    temps = [G.nodes[n]["temp_c"] for n in G.nodes]
    unique_temps = sorted(set(temps))
    print(f"   Temperature range across all nodes: min={min(temps)}, max={max(temps)}, "
          f"unique values={len(unique_temps)} -> {unique_temps[:15]}{'...' if len(unique_temps) > 15 else ''}")

    print("3) Computing heat-aware edge costs...")
    G = compute_cool_costs(G, heat_weight=config.HEAT_WEIGHT)

    print("4) Planning shortest vs coolest route...")
    source, target = 0, G.number_of_nodes() - 1  # opposite corners of the grid
    result = plan_routes(G, source, target)

    s = result["shortest_route"]
    c = result["coolest_route"]
    comp = result["comparison"]

    print("\n--- RESULTS ---")
    print(f"Shortest route: {s['distance_m']} m, avg temp {s['avg_temp_c']}°C, max temp {s['max_temp_c']}°C")
    print(f"Coolest route:  {c['distance_m']} m, avg temp {c['avg_temp_c']}°C, max temp {c['max_temp_c']}°C")
    print(f"\n=> Coolest route is {comp['extra_distance_m']} m longer, "
          f"but {comp['temp_reduction_c']}°C cooler on average.")

    # --- Visualization ---
    print("\n5) Saving visualization to route_comparison.png ...")
    fig, ax = plt.subplots(figsize=(8, 8))

    xs = [G.nodes[n]["x"] for n in G.nodes]
    ys = [G.nodes[n]["y"] for n in G.nodes]
    temps = [G.nodes[n]["temp_c"] for n in G.nodes]

    sc = ax.scatter(xs, ys, c=temps, cmap="RdYlBu_r", s=60, zorder=2, label="_nolegend_")
    plt.colorbar(sc, ax=ax, label="Temperature (°C)")

    for u, v in G.edges:
        ax.plot([G.nodes[u]["x"], G.nodes[v]["x"]],
                 [G.nodes[u]["y"], G.nodes[v]["y"]],
                 color="lightgray", linewidth=0.7, zorder=1)

    sx = [pt[1] for pt in s["coordinates"]]
    sy = [pt[0] for pt in s["coordinates"]]
    ax.plot(sx, sy, color="black", linewidth=2.5, linestyle="--", label="Shortest route", zorder=3)

    cx = [pt[1] for pt in c["coordinates"]]
    cy = [pt[0] for pt in c["coordinates"]]
    ax.plot(cx, cy, color="blue", linewidth=3, label="Coolest route", zorder=4)

    ax.set_title("Cool Route Planner — Shortest vs Coolest Path (synthetic demo data)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.legend()
    plt.tight_layout()
    plt.savefig("route_comparison.png", dpi=150)
    print("   -> Saved: route_comparison.png")


if __name__ == "__main__":
    main()
