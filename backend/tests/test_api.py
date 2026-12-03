import os
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

for name in ("AGGREGATES_DIR", "TRIPS_FILE", "ZONES_FILE"):  # these tests always run on the bundled sample
    os.environ.pop(name, None)

from app import mobility  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
DATA = Path(__file__).resolve().parents[1] / "data"


def test_load_accepts_tlc_column_name_and_drops_bad_rows(tmp_path):
    path = tmp_path / "t.csv"
    pd.DataFrame({"tpep_pickup_datetime": ["2024-01-06 08:10:00", "2024-01-08 23:00:00", "2024-01-08 10:00:00"],
                  "PULocationID": [1, 2, 3], "DOLocationID": [2, 1, 1],
                  "trip_distance": [1.0, 2.0, 0.0], "fare_amount": [5.0, 9.0, 4.0]}).to_csv(path, index=False)
    trips = mobility.load_trips(path)
    assert len(trips) == 2 and trips.hour.tolist() == [8, 23] and trips.weekend.tolist() == [True, False]


def test_summary_and_hourly():
    s = client.get("/api/summary").json()
    assert s["trips"] > 1000 and 0 <= s["busiest_hour"] <= 23 and s["is_sample"]
    h = client.get("/api/hourly").json()
    assert len(h["weekday"]) == 24 and len(h["weekend"]) == 24


def test_zone_filter_by_hour_reduces_counts():
    all_day = sum(z["pickups"] for z in client.get("/api/zones").json()["zones"])
    one_hour = sum(z["pickups"] for z in client.get("/api/zones", params={"hour": 8}).json()["zones"])
    assert 0 < one_hour < all_day


def test_airport_flows_only_involve_airports():
    flows = client.get("/api/flows", params={"airport_only": True, "top": 5}).json()["flows"]
    assert flows and all("Airport" in f["origin"] or "Airport" in f["destination"] for f in flows)


def test_aggregates_survive_a_round_trip_to_disk(tmp_path):
    agg = mobility.aggregate(mobility.load_trips(DATA / "sample_trips.csv"))
    zones = mobility.load_zones(DATA / "sample_zones.csv")
    mobility.save_aggregates(agg, tmp_path)
    loaded = mobility.load_aggregates(tmp_path)
    assert mobility.summary(loaded) == mobility.summary(agg) and mobility.hourly(loaded) == mobility.hourly(agg)
    assert mobility.zone_activity(loaded, zones, hour=8) == mobility.zone_activity(agg, zones, hour=8)
    assert mobility.flows(loaded, zones) == mobility.flows(agg, zones)


def test_keep_main_month_drops_stray_dates():
    trips = pd.DataFrame({"pickup_datetime": pd.to_datetime(["2024-01-03", "2024-01-09", "2009-01-01", "2024-02-01"])})
    assert mobility.keep_main_month(trips).pickup_datetime.dt.day.tolist() == [3, 9]
