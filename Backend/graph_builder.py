"""
Builds the road network graph used for routing.

Two ways to get a graph:
1. build_real_graph(place_name) — uses OSMnx to download the real street
   network for a place (e.g. "Karachi, Pakistan" or "Phoenix, Arizona, USA")
   from OpenStreetMap. Requires internet access and `pip install osmnx`.

2. build_synthetic_grid_graph(...) — builds a small synthetic grid of
   streets so you can develop and test the routing + heat logic without
   needing internet or OSM data. Good for local dev / demoing the concept.
"""

import networkx as nx
import math


def build_real_graph(place_name: str):
    """Requires: pip install osmnx"""
    import osmnx as ox
    G = ox.graph_from_place(place_name, network_type="walk")
    G = ox.project_graph(G, to_crs="EPSG:4326")  # keep lat/lon
    return G


def build_synthetic_grid_graph(center_lat: float, center_lon: float,
                                rows: int = 24, cols: int = 24,
                                spacing_deg: float = 0.0018):
    """
    Creates a synthetic street grid (like city blocks) centered on
    (center_lat, center_lon). Each node has 'y' (lat) and 'x' (lon)
    attributes, same convention OSMnx uses, so the rest of the code
    doesn't need to care whether the graph is real or synthetic.
    """
    G = nx.Graph()

    def node_id(r, c):
        return r * cols + c

    for r in range(rows):
        for c in range(cols):
            lat = center_lat + (r - rows / 2) * spacing_deg
            lon = center_lon + (c - cols / 2) * spacing_deg
            G.add_node(node_id(r, c), y=lat, x=lon)

    def haversine_m(lat1, lon1, lat2, lon2):
        R = 6371000
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlmb = math.radians(lon2 - lon1)
        a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
        return 2 * R * math.asin(math.sqrt(a))

    for r in range(rows):
        for c in range(cols):
            n1 = node_id(r, c)
            if c + 1 < cols:
                n2 = node_id(r, c + 1)
                d = haversine_m(G.nodes[n1]["y"], G.nodes[n1]["x"], G.nodes[n2]["y"], G.nodes[n2]["x"])
                G.add_edge(n1, n2, length=d)
            if r + 1 < rows:
                n2 = node_id(r + 1, c)
                d = haversine_m(G.nodes[n1]["y"], G.nodes[n1]["x"], G.nodes[n2]["y"], G.nodes[n2]["x"])
                G.add_edge(n1, n2, length=d)

    return G
