"""
FastAPI backend for TerraTherm — GIS-powered coolest-route planner.

Run with:
    uvicorn main:app --reload --port 8000

Endpoints:
    GET  /health
    POST /route   { "origin": [lat, lon], "destination": [lat, lon] }
         -> shortest route, coolest route, and comparison stats

On startup, builds (and caches in memory) a road-network graph with
temperatures annotated, so repeated /route calls are fast. For a real
deployment, swap build_synthetic_grid_graph(...) for build_real_graph(
"Your City, Country") to use real OpenStreetMap streets (requires
`pip install osmnx` and internet access).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import networkx as nx

from fortyguard_client import FortyGuardClient
from graph_builder import build_synthetic_grid_graph, build_real_graph
from route_planner import annotate_temperatures, compute_cool_costs, plan_routes
import config

app = FastAPI(title="TerraTherm API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # fine for a hackathon demo; restrict in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------
# Configuration comes from backend/config.py (API key, city, tuning).
# Environment variables, if set, override config.py values.
# ---------------------------------------------------------------------
CENTER_LAT = float(os.environ.get("CITY_CENTER_LAT", config.CITY_CENTER_LAT))
CENTER_LON = float(os.environ.get("CITY_CENTER_LON", config.CITY_CENTER_LON))
USE_REAL_OSM = os.environ.get("USE_REAL_OSM", str(config.USE_REAL_OSM)).lower() == "true"
REAL_PLACE_NAME = os.environ.get("REAL_PLACE_NAME", config.CITY_NAME)
HEAT_WEIGHT = float(os.environ.get("HEAT_WEIGHT", config.HEAT_WEIGHT))

_graph_cache = {"G": None}


def get_graph():
    if _graph_cache["G"] is None:
        client = FortyGuardClient()  # uses FORTYGUARD_API_KEY env var if set
        if USE_REAL_OSM:
            G = build_real_graph(REAL_PLACE_NAME)
        else:
            G = build_synthetic_grid_graph(CENTER_LAT, CENTER_LON, rows=24, cols=24, spacing_deg=0.0018)
        G = annotate_temperatures(G, client)
        G = compute_cool_costs(G, heat_weight=HEAT_WEIGHT)
        _graph_cache["G"] = G
    return _graph_cache["G"]


class RouteRequest(BaseModel):
    origin: list       # [lat, lon]
    destination: list  # [lat, lon]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/config")
def get_config():
    """Lets the frontend auto-center the map on whatever city is set in config.py,
    so index.html never needs manual coordinate edits when you switch cities."""
    return {
        "city_name": REAL_PLACE_NAME,
        "center_lat": CENTER_LAT,
        "center_lon": CENTER_LON,
    }


def _nearest_node(G, lat, lon):
    return min(G.nodes, key=lambda n: (G.nodes[n]["y"] - lat) ** 2 + (G.nodes[n]["x"] - lon) ** 2)


@app.post("/route")
def route(req: RouteRequest):
    G = get_graph()
    try:
        source = _nearest_node(G, req.origin[0], req.origin[1])
        target = _nearest_node(G, req.destination[0], req.destination[1])
        result = plan_routes(G, source, target)
    except nx.NetworkXNoPath:
        raise HTTPException(status_code=400, detail="No path found between these points.")
    return result


if __name__ == "__main__":
    import uvicorn
    # Hosting platforms like Render/Railway inject a PORT env var —
    # fall back to 8000 for local runs.
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
