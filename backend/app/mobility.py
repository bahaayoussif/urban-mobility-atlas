"""Aggregate taxi trips by zone and hour.

The API answers every question from four small tables (see `aggregate`). They
are built in memory for small files, or once on disk by
scripts/aggregate_trips.py so the service never has to read a full month.

Trips need: pickup_datetime, PULocationID, DOLocationID, trip_distance, fare_amount.
Zones need: LocationID, Zone, Borough, lat, lon.
NYC TLC yellow-taxi files work as-is (their pickup column is renamed on load).
"""
from __future__ import annotations

from pathlib import Path

import json

import pandas as pd

PICKUP_ALIASES = ("pickup_datetime", "tpep_pickup_datetime", "lpep_pickup_datetime")
TRIP_COLUMNS = ["PULocationID", "DOLocationID", "trip_distance", "fare_amount"]
TABLES = ("hourly", "zone_hour", "flows")


def load_trips(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq
        pickup = next(c for c in PICKUP_ALIASES if c in pq.read_schema(path).names)
        df = pd.read_parquet(path, columns=[pickup, *TRIP_COLUMNS])  # only the columns we need
    else:
        df = pd.read_csv(path)
        pickup = next(c for c in PICKUP_ALIASES if c in df.columns)
    df = df[[pickup, *TRIP_COLUMNS]].rename(columns={pickup: "pickup_datetime"})
    df["pickup_datetime"] = pd.to_datetime(df["pickup_datetime"])
    df["hour"] = df.pickup_datetime.dt.hour
    df["weekend"] = df.pickup_datetime.dt.day_of_week >= 5
    return df[(df.trip_distance > 0) & (df.fare_amount > 0)].reset_index(drop=True)


def keep_main_month(trips: pd.DataFrame) -> pd.DataFrame:
    """Drop trips outside the file's main calendar month (TLC files carry a few stray dates)."""
    month = trips.pickup_datetime.dt.to_period("M")
    return trips[month == month.mode()[0]].reset_index(drop=True)


def load_zones(path: Path) -> pd.DataFrame:
    return pd.read_csv(path).dropna(subset=["lat", "lon"])


def aggregate(trips: pd.DataFrame) -> dict:
    """Reduce trips to the tables the API reads: summary, hourly, zone_hour, flows."""
    pickups = trips.groupby(["PULocationID", "hour"]).size().rename("pickups")
    dropoffs = trips.groupby(["DOLocationID", "hour"]).size().rename("dropoffs")  # by pickup hour
    pickups.index.names = dropoffs.index.names = ["LocationID", "hour"]
    day = trips.pickup_datetime.dt.normalize()
    return {
        "summary": {
            "trips": int(len(trips)),
            "median_distance": float(trips.trip_distance.median()),
            "median_fare": float(trips.fare_amount.median()),
            "busiest_hour": int(trips.hour.value_counts().idxmax()),
            "from": str(trips.pickup_datetime.min().date()),
            "to": str(trips.pickup_datetime.max().date()),
            "days": {"weekday": int(day[~trips.weekend].nunique()), "weekend": int(day[trips.weekend].nunique())},
        },
        "hourly": trips.groupby(["weekend", "hour"]).size().rename("trips").reset_index(),
        "zone_hour": pd.concat([pickups, dropoffs], axis=1).fillna(0).astype(int).reset_index(),
        "flows": trips.groupby(["PULocationID", "DOLocationID"])
                      .agg(trips=("fare_amount", "size"), median_fare=("fare_amount", "median")).reset_index(),
    }


def save_aggregates(agg: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "summary.json").write_text(json.dumps(agg["summary"], indent=2))
    for name in TABLES:
        agg[name].to_csv(folder / f"{name}.csv", index=False)


def load_aggregates(folder: Path) -> dict:
    agg = {name: pd.read_csv(folder / f"{name}.csv") for name in TABLES}
    return {"summary": json.loads((folder / "summary.json").read_text()), **agg}


def summary(agg: dict) -> dict:
    return {k: v for k, v in agg["summary"].items() if k != "days"}


def hourly(agg: dict) -> dict:
    """Average trips per hour of day, weekdays and weekends separately."""
    out = {}
    for name, weekend in (("weekday", False), ("weekend", True)):
        part = agg["hourly"][agg["hourly"].weekend == weekend].set_index("hour").trips
        counts = part.reindex(range(24), fill_value=0) / max(agg["summary"]["days"][name], 1)
        out[name] = [{"x": h, "y": float(v)} for h, v in counts.items()]
    return out


def zone_activity(agg: dict, zones: pd.DataFrame, hour: int | None = None) -> list[dict]:
    counts = agg["zone_hour"]
    if hour is not None:
        counts = counts[counts.hour == hour]
    counts = counts.groupby("LocationID")[["pickups", "dropoffs"]].sum()
    table = zones.set_index("LocationID").join(counts, how="inner")
    table = table[(table.pickups + table.dropoffs) > 0].sort_values("pickups", ascending=False)
    return [{"zone_id": int(i), "zone": r.Zone, "borough": r.Borough, "lat": float(r.lat), "lon": float(r.lon),
             "pickups": int(r.pickups), "dropoffs": int(r.dropoffs)} for i, r in table.iterrows()]


def flows(agg: dict, zones: pd.DataFrame, top: int = 15, airport_only: bool = False) -> list[dict]:
    """Most common origin-destination pairs."""
    names = zones.set_index("LocationID").Zone
    pairs = agg["flows"].copy()
    pairs["origin"] = pairs.PULocationID.map(names)
    pairs["destination"] = pairs.DOLocationID.map(names)
    pairs = pairs.dropna(subset=["origin", "destination"])
    if airport_only:
        pairs = pairs[pairs.origin.str.contains("Airport") | pairs.destination.str.contains("Airport")]
    pairs = pairs.sort_values("trips", ascending=False).head(top)
    return [{"origin": r.origin, "destination": r.destination, "trips": int(r.trips), "median_fare": float(r.median_fare)}
            for r in pairs.itertuples()]
