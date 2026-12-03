"""Aggregate taxi trips by zone and hour.

Trips need: pickup_datetime, PULocationID, DOLocationID, trip_distance, fare_amount.
Zones need: LocationID, Zone, Borough, lat, lon.
NYC TLC yellow-taxi files work as-is (their pickup column is renamed on load).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

PICKUP_ALIASES = ("pickup_datetime", "tpep_pickup_datetime", "lpep_pickup_datetime")
TRIP_COLUMNS = ["PULocationID", "DOLocationID", "trip_distance", "fare_amount"]


def load_trips(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    pickup = next(c for c in PICKUP_ALIASES if c in df.columns)
    df = df[[pickup, *TRIP_COLUMNS]].rename(columns={pickup: "pickup_datetime"})
    df["pickup_datetime"] = pd.to_datetime(df["pickup_datetime"])
    df["hour"] = df.pickup_datetime.dt.hour
    df["weekend"] = df.pickup_datetime.dt.day_of_week >= 5
    return df[(df.trip_distance > 0) & (df.fare_amount > 0)].reset_index(drop=True)


def load_zones(path: Path) -> pd.DataFrame:
    return pd.read_csv(path).dropna(subset=["lat", "lon"])


def summary(trips: pd.DataFrame) -> dict:
    return {
        "trips": int(len(trips)),
        "median_distance": float(trips.trip_distance.median()),
        "median_fare": float(trips.fare_amount.median()),
        "busiest_hour": int(trips.hour.value_counts().idxmax()),
        "from": str(trips.pickup_datetime.min().date()),
        "to": str(trips.pickup_datetime.max().date()),
    }


def hourly(trips: pd.DataFrame) -> dict:
    """Average trips per hour of day, weekdays and weekends separately."""
    out = {}
    for name, part in (("weekday", trips[~trips.weekend]), ("weekend", trips[trips.weekend])):
        days = max(part.pickup_datetime.dt.date.nunique(), 1)
        counts = part.hour.value_counts().reindex(range(24), fill_value=0) / days
        out[name] = [{"x": h, "y": float(v)} for h, v in counts.items()]
    return out


def zone_activity(trips: pd.DataFrame, zones: pd.DataFrame, hour: int | None = None) -> list[dict]:
    if hour is not None:
        trips = trips[trips.hour == hour]
    pickups = trips.PULocationID.value_counts().rename("pickups")
    dropoffs = trips.DOLocationID.value_counts().rename("dropoffs")
    table = zones.set_index("LocationID").join([pickups, dropoffs]).fillna({"pickups": 0, "dropoffs": 0})
    table = table[(table.pickups + table.dropoffs) > 0].sort_values("pickups", ascending=False)
    return [{"zone_id": int(i), "zone": r.Zone, "borough": r.Borough, "lat": float(r.lat), "lon": float(r.lon),
             "pickups": int(r.pickups), "dropoffs": int(r.dropoffs)} for i, r in table.iterrows()]


def flows(trips: pd.DataFrame, zones: pd.DataFrame, top: int = 15, airport_only: bool = False) -> list[dict]:
    """Most common origin-destination pairs."""
    names = zones.set_index("LocationID").Zone
    pairs = trips.groupby(["PULocationID", "DOLocationID"]).agg(trips=("fare_amount", "size"), median_fare=("fare_amount", "median"))
    pairs = pairs.reset_index()
    pairs["origin"] = pairs.PULocationID.map(names)
    pairs["destination"] = pairs.DOLocationID.map(names)
    pairs = pairs.dropna(subset=["origin", "destination"])
    if airport_only:
        pairs = pairs[pairs.origin.str.contains("Airport") | pairs.destination.str.contains("Airport")]
    pairs = pairs.sort_values("trips", ascending=False).head(top)
    return [{"origin": r.origin, "destination": r.destination, "trips": int(r.trips), "median_fare": float(r.median_fare)}
            for r in pairs.itertuples()]
