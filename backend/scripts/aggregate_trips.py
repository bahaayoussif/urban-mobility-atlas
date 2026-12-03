"""Pre-aggregate a month of trips so the API never loads the raw file.

    python scripts/aggregate_trips.py --trips data/yellow_tripdata_2024-01.parquet
    AGGREGATES_DIR=data/aggregates ZONES_FILE=data/zones.csv uvicorn app.main:app

Writes summary.json, hourly.csv, zone_hour.csv and flows.csv. Only the five
columns the app uses are read, but those are held in memory while this runs.
"""
import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app import mobility  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trips", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=BACKEND / "data" / "aggregates")
    args = parser.parse_args()
    valid = mobility.load_trips(args.trips)
    trips = mobility.keep_main_month(valid)
    agg = mobility.aggregate(trips)
    mobility.save_aggregates(agg, args.out)
    print(f"Kept {len(trips):,} trips ({len(valid) - len(trips):,} outside the main month dropped)")
    print(f"Wrote {len(agg['zone_hour']):,} zone-hour rows and {len(agg['flows']):,} flows to {args.out}")
