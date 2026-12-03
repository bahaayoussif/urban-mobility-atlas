"""Build zones.csv (with centre points) from the NYC TLC taxi zone shapefile.

The TLC publishes trip files and the zone shapefile on its "TLC Trip Record
Data" page. Download one month of yellow taxi trips (a .parquet file) and
taxi_zones.zip, unzip the shapefile, then:

    pip install geopandas
    python scripts/prepare_zones.py --shapefile /path/to/taxi_zones.shp

Then pre-aggregate the trips with scripts/aggregate_trips.py. Run against the
shapefile published in 2024 (263 zones); check the column names if a later
layout complains.
"""
import argparse
from pathlib import Path

if __name__ == "__main__":
    import geopandas as gpd

    parser = argparse.ArgumentParser()
    parser.add_argument("--shapefile", required=True, type=Path)
    args = parser.parse_args()
    zones = gpd.read_file(args.shapefile)
    centres = zones.geometry.centroid.to_crs(epsg=4326)  # centroid in the projected CRS, then to lat/lon
    out = zones[["LocationID", "zone", "borough"]].rename(columns={"zone": "Zone", "borough": "Borough"})
    out["lat"], out["lon"] = centres.y, centres.x
    path = Path(__file__).resolve().parents[1] / "data" / "zones.csv"
    out.to_csv(path, index=False)
    print(f"Wrote {len(out)} zones to {path}")
