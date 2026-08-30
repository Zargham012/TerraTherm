# TerraTherm — FortyGuard Hackathon'26 (Track 01: Resilient Cities & Infrastructure)

A GIS-powered routing app that suggests the **"coolest route"** instead of the shortest one —
combining FortyGuard's hyperlocal temperature data with a geographic street network (GIS),
so pedestrians, cyclists, and delivery workers can reduce their heat exposure.

The name **TerraTherm** comes from two roots: *Terra* (a GIS/mapping term for earth/geography)
+ *Therm* (temperature/thermal science) — i.e. "geography-aware heat intelligence".

## Project structure

```
terratherm/
├── backend/
│   ├── config.py               # API key + location — the one file you need to edit
│   ├── fortyguard_client.py    # FortyGuard API client (real + mock mode)
│   ├── graph_builder.py        # road network: real OSM (osmnx) or synthetic grid
│   ├── route_planner.py        # core algorithm: distance + heat -> coolest path
│   └── main.py                 # FastAPI server, exposes POST /route
├── frontend/
│   └── index.html              # Leaflet map UI (click origin/destination, see routes)
├── demo_test.py                 # offline test script (no API key/internet needed)
├── Procfile                     # deployment start command (Render/Railway)
├── requirements.txt
└── README.md
```

## How it works (mechanism)

1. A road network graph is built (nodes = intersections, edges = streets).
2. Every node's temperature is fetched from the FortyGuard API.
3. Every edge's (street's) "cost" = its **length + a heat penalty** (the hotter the
   street, the higher its cost).
4. Dijkstra's algorithm (via networkx's `shortest_path`) runs twice:
   - `weight="length"` → the normal **shortest route**
   - `weight="cool_cost"` → our **coolest route**
5. Both routes are drawn on the map, along with comparison stats (how much extra
   distance, how much the temperature dropped).

## Step 1 — Install dependencies

```bash
cd terratherm
pip install -r requirements.txt
```

(`osmnx` is only needed if you want to use real OpenStreetMap data — it's optional
for now, since the synthetic grid already works fully offline.)

## Step 2 — Run the offline demo test first (no API key needed)

This is a proof-of-concept: without a FortyGuard API key, it tests the entire
pipeline on synthetic mock data and saves a visualization (`route_comparison.png`).

```bash
python3 demo_test.py
```

In the terminal you'll see a shortest-vs-coolest route comparison, and the map
visualization will be saved to `route_comparison.png` (the blue line = the coolest
route, avoiding the hot zones).

## Step 3 — Set your real FortyGuard API key

Open `backend/config.py` and find this line:

```python
FORTYGUARD_API_KEY = "PUT_YOUR_KEY_HERE"
```

Replace `"PUT_YOUR_KEY_HERE"` with your real key. Just doing this will automatically
switch the system from **mock mode to real FortyGuard data** — no other file needs
to be edited.

The location is also set in this same file (`backend/config.py`) — currently set to
**Phoenix, Arizona** (FortyGuard used this exact city in their own hackathon demo,
so data availability is guaranteed there). If you want to try a different US city
(Miami, Las Vegas, LA), copy one of the commented-out options in `config.py`.

**This is all you need to change to switch cities** — the 3 lines `CITY_NAME`,
`CITY_CENTER_LAT`, `CITY_CENTER_LON` in `config.py`. The entire system (mock test
data, backend API, and the frontend map's center) will automatically follow the
new city — you don't need to hunt down coordinates in any other file (all the
files are already linked together for this).

Also, take a moment to confirm `FORTYGUARD_BASE_URL` and the endpoint paths (in
`fortyguard_client.py`) against FortyGuard's official docs (`docs-api.fortyguard.com`)
— the current values are a best-effort match to their public examples.

## Step 4 — Use a real city's road network (optional, requires internet)

If you want real streets instead of the synthetic grid (e.g. Karachi's actual streets):

```bash
export USE_REAL_OSM=true
export REAL_PLACE_NAME="Karachi, Pakistan"
pip install osmnx
```

If FortyGuard's Karachi data turns out to be thin, try a backup city (e.g.
`"Phoenix, Arizona, USA"`).

## Step 5 — Run the backend server

```bash
cd backend
uvicorn main:app --reload --port 8000
```

The backend will run at `http://localhost:8000`. To test it:
`http://localhost:8000/health` should return `{"status":"ok"}`.

## Step 6 — Open the frontend

Double-click `frontend/index.html` to open it directly in your browser
(or serve it with `python3 -m http.server`). On the map:

1. Click one spot → sets the origin.
2. Click a second spot → sets the destination.
3. Click "Plan cool route".
4. Both routes will appear on the map — a white dashed line (shortest) and a
   blue line (coolest) — along with comparison stats in the left panel.

## Deploying (so judges can open it from anywhere)

Localhost is only for your own dev/testing — for judges, you'll need to deploy
two things online: the **backend** (on Render) and the **frontend**
(on Vercel/Netlify). Both are free-tier friendly.

### A) Push the code to GitHub (required for deployment)

```bash
cd terratherm
git init
git add .
git commit -m "TerraTherm - initial version"
```
Create a new repo on GitHub and push (`git remote add origin ...` then `git push`).

### B) Deploy the backend — Render.com (free)

1. Create an account at [render.com](https://render.com) (you can sign in with GitHub).
2. **New +** → **Web Service** → select your GitHub repo.
3. Settings:
   - **Root Directory:** leave blank (repo root)
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
     (this is also in the `Procfile`, which Render can auto-detect too)
   - **Instance Type:** Free
4. Under **Environment Variables** (if you'd rather not hardcode the API key in
   `config.py`), add: `FORTYGUARD_API_KEY = your_real_key`
5. Click **Deploy**. Within 2–3 minutes the backend will be live, giving you a
   URL like:
   ```
   https://terratherm-backend.onrender.com
   ```
6. Test it: append `/health` to that URL — it should return `{"status":"ok"}`.

> **Note:** Render's free tier puts the service to sleep after some inactivity,
> and the first request after that takes ~30–50 seconds to wake it up. Open the
> link yourself once before your demo/judging session to "wake it up" in advance.

### C) Update the frontend's backend URL

Open `frontend/index.html`, find this line:

```javascript
const BACKEND_URL = "http://localhost:8000";
```

Replace it with your Render backend URL:

```javascript
const BACKEND_URL = "https://terratherm-backend.onrender.com";
```

### D) Deploy the frontend — Netlify (easiest, drag & drop)

1. Open [app.netlify.com/drop](https://app.netlify.com/drop).
2. Drag the `frontend` folder straight into your browser.
3. You'll instantly get a live URL, like `https://terratherm.netlify.app`.

**Or via Vercel (connected to GitHub):**
1. [vercel.com](https://vercel.com) → New Project → select your repo.
2. Set **Root Directory** to `frontend`.
3. Click Deploy — no build step needed (it's plain HTML).

### E) Final test

Open your Netlify/Vercel URL in a browser (from any device/platform — this is
exactly what judges will do), click two points on the map, click "Plan cool
route". If the Render backend is asleep, the first request may be a bit slow —
that's normal.

### Give these 2 links in your submission

- **Live demo link:** your Netlify/Vercel frontend URL
- **GitHub repo link:** your code repo (which should also include this README)

## Submission checklist

- [ ] GitHub repo (push all this code)
- [ ] Setup instructions in the README (this file already has them)
- [ ] **Live deployment** — backend on Render, frontend on Netlify/Vercel (see "Deploying" section above)
- [ ] 2–3 minute demo video (screen-record yourself planning a route on the live deployed link)
- [ ] Short write-up: problem, solution, tech stack, next steps

## Tuning

Try changing the `HEAT_WEIGHT` variable in `backend/main.py` — the higher it is,
the more the algorithm will trade off distance to avoid heat.
