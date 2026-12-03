# Urban Mobility Atlas

**Portfolio role:** Data Analyst (geospatial)

Where and when taxi trips happen: a map of pickups by zone (filterable by hour), average trips per hour on weekdays and weekends, and the busiest routes including airport flows.

Stack: Python, FastAPI, React (Vite).

## Run it

Backend (Python 3.10+):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (Node 18+), in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dev server forwards `/api` calls to the backend on port 8000.
Interactive API docs are at http://localhost:8000/docs.

Tests:

```bash
cd backend && pytest
```

The 4 tests pass on Python 3.12 (pandas 3.1, FastAPI 0.165). Python 3.9 does
not work: the app fails to import on the `int | None` annotation.

## Run it with Docker

```bash
docker compose up --build
```

Open http://localhost:8080 (API docs at http://localhost:8000/docs).

Measured on an Apple Silicon Mac with Docker 29.9 (December 2026):

- A first build with base images already pulled took about 80 seconds and both containers started without changes.
- Image sizes: backend 506 MB, frontend 50 MB.
- With the bundled sample loaded the backend container used about 89 MiB of memory and nginx about 17 MiB.
- Through nginx on port 8080, `/api/summary`, `/api/hourly`, `/api/zones?hour=8` and `/api/flows?airport_only=true` all returned 200 in under 50 ms, and the built page and its assets (298 kB of JavaScript, 18 kB of CSS, uncompressed) were served.
- The 4 tests also pass inside the backend container.

The page was checked with HTTP requests only; it was not opened in a browser as part of that run.

## How it works

- `app/mobility.py`: loading, hourly profile, zone activity, origin-destination flows.
- `app/main.py`: `GET /api/summary`, `/api/hourly`, `/api/zones?hour=`, `/api/flows?airport_only=`.
- `scripts/prepare_zones.py`: builds zone centre points from the TLC shapefile.

## Use real data

The project runs immediately on a small bundled sample. To switch to real data:

From the NYC **TLC Trip Record Data** page, download one month of yellow taxi trips (`.parquet`) and the taxi zone shapefile.

```bash
cd backend
pip install geopandas
python scripts/prepare_zones.py --shapefile /path/to/taxi_zones.shp
TRIPS_FILE=/path/to/yellow_tripdata_2024-01.parquet ZONES_FILE=data/zones.csv uvicorn app.main:app --reload
```

## What is real and what is not

- The bundled trips are **invented**: 20,000 trips over 28 days (2024-01-01 to 2024-01-28) between 20 fictional zones placed on a grid over New York so the map has something to show. Their median distance (4.01) and median fare (13.33) come from the generator, not from any real city.
- `prepare_zones.py` and Parquet loading were not run against real TLC files here.
- A full month is several million rows and loads into memory. Sample it, or pre-aggregate, before deploying.
- The map uses OpenStreetMap tiles, so the browser needs internet access.
