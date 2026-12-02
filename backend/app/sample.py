"""Invented trips between fictional zones laid out on a grid, so the app runs offline."""
from pathlib import Path

import numpy as np
import pandas as pd


def make_sample(data_dir: Path, trips: int = 20_000, seed: int = 0) -> None:
    rng = np.random.default_rng(seed)
    data_dir.mkdir(parents=True, exist_ok=True)
    zones = []
    for i in range(20):
        row, col = divmod(i, 5)
        name = f"Sample Airport {'AB'[i - 18]}" if i >= 18 else f"Sample Zone {i + 1}"
        zones.append((i + 1, name, f"District {row + 1}", 40.70 + row * 0.025, -74.02 + col * 0.03))
    zones = pd.DataFrame(zones, columns=["LocationID", "Zone", "Borough", "lat", "lon"])
    zones.to_csv(data_dir / "sample_zones.csv", index=False)

    popularity = rng.dirichlet(np.ones(20) * 0.8)
    hour_weights = np.array([2, 1, 1, 1, 1, 2, 4, 7, 9, 7, 6, 6, 7, 6, 6, 7, 8, 10, 10, 8, 6, 5, 4, 3], dtype=float)
    start = pd.Timestamp("2024-01-01")
    day = rng.integers(0, 28, trips)
    hour = rng.choice(24, trips, p=hour_weights / hour_weights.sum())
    pu = rng.choice(20, trips, p=popularity) + 1
    do = rng.choice(20, trips, p=popularity) + 1
    coords = zones.set_index("LocationID")[["lat", "lon"]]
    dist = np.hypot(*(coords.loc[pu].to_numpy() - coords.loc[do].to_numpy()).T) * 60 + rng.uniform(0.3, 1.5, trips)
    pd.DataFrame({
        "pickup_datetime": start + pd.to_timedelta(day, unit="D") + pd.to_timedelta(hour, unit="h") + pd.to_timedelta(rng.integers(0, 3600, trips), unit="s"),
        "PULocationID": pu, "DOLocationID": do,
        "trip_distance": dist.round(2), "fare_amount": (3 + dist * 2.6 + rng.normal(0, 1.2, trips)).clip(3).round(2),
    }).to_csv(data_dir / "sample_trips.csv", index=False)
