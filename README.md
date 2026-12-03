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

The 6 tests pass on Python 3.12 (pandas 3.1, FastAPI 0.165). Python 3.9 does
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
- The 6 tests also pass inside the backend container.

To serve pre-aggregated real data (see below) from the containers, build with the two settings exported:

```bash
AGGREGATES_DIR=data/aggregates ZONES_FILE=data/zones.csv docker compose up --build
```

The raw `.parquet` and shapefile stay out of the image; the aggregates and `zones.csv` (1.2 MB with the sample) are copied in.

## How it works

- `app/mobility.py`: loading, then reducing trips to four small tables (summary, hourly, zone by hour, origin-destination flows) that every endpoint reads.
- `app/main.py`: `GET /api/summary`, `/api/hourly`, `/api/zones?hour=`, `/api/flows?airport_only=`.
- `scripts/prepare_zones.py`: builds zone centre points from the TLC shapefile.
- `scripts/aggregate_trips.py`: writes those tables to `data/aggregates/` once, so the service never opens the raw month.

## Use real data

The project runs immediately on a small bundled sample. To switch to real data:

From the NYC **TLC Trip Record Data** page, download one month of yellow taxi trips (`.parquet`) and the taxi zone shapefile.

```bash
cd backend
pip install geopandas
python scripts/prepare_zones.py --shapefile data/taxi_zones/taxi_zones.shp
python scripts/aggregate_trips.py --trips data/yellow_tripdata_2024-01.parquet
AGGREGATES_DIR=data/aggregates ZONES_FILE=data/zones.csv uvicorn app.main:app --reload
```

The downloads and everything built from them are git-ignored. `TRIPS_FILE=/path/to/file` still works for a file small enough to load at startup.

### Checked against January 2024

Measured with `yellow_tripdata_2024-01.parquet` (50 MB, 2,964,624 rows) and the 263-zone shapefile:

- 2,869,697 trips are kept. Rows with a zero or negative distance or fare are dropped, and so are 17 with a pickup date outside January.
- Aggregation took about 5 seconds and peaked at about 820 MB of memory. It writes 5,958 zone-hour rows and 25,456 routes, 465 kB in total.
- Serving from the aggregates the API process used about 130 MiB; pointing `TRIPS_FILE` at the same month used about 700 MiB. In Docker the backend container used 91 to 95 MiB.
- Every number the API returns was compared with an independent DuckDB query of the raw file: the summary, pickups and drop-offs for all 260 zones with activity, pickups per zone for each of the 24 hours, both hourly profiles, and the top routes. All matched exactly.
- Median distance is 1.7 miles and median fare $12.80. Weekdays peak at 18:00 with about 6,945 trips per hour, weekends at 16:00 with about 6,027.
- The busiest pickup zones are Midtown Center (140,140), Upper East Side South (140,120) and JFK Airport (138,450). The busiest route is Upper East Side South to Upper East Side North (21,641 trips); the busiest airport route is JFK to Times Sq/Theatre District (5,759 trips, median fare $70).
- The page was rendered in headless Chrome against the Docker stack: the circles sit on Manhattan, LaGuardia and JFK where expected.

## What is real and what is not

- The bundled trips are **invented**: 20,000 trips over 28 days (2024-01-01 to 2024-01-28) between 20 fictional zones placed on a grid over New York so the map has something to show. Their median distance (4.01) and median fare (13.33) come from the generator, not from any real city.
- Real data was run for one file only, yellow taxi January 2024. Other months, green taxi files and newer shapefile layouts are untested.
- The aggregation script itself holds the month's five needed columns in memory (about 820 MB at peak for January 2024). Only the service is kept small.
- Zones 264 and 265 (unknown and outside the city) have no shape, so their trips are left off the map and the routes table: 10,379 pickups, 0.36% of January 2024.
- Drop-offs are counted by the hour the trip started, not the hour it ended.
- Circles in Midtown and the Upper East Side overlap at the opening zoom; zoom in to separate them.
- The map was checked from screenshots. The hour filter, the airport checkbox and the popups were not clicked in a browser, though the endpoints behind them were tested.
- The map uses OpenStreetMap tiles, so the browser needs internet access.
