"""FastAPI service for the mobility atlas."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from . import mobility, sample

DATA = Path(__file__).resolve().parents[1] / "data"
TRIPS = Path(os.getenv("TRIPS_FILE", DATA / "sample_trips.csv"))
ZONES = Path(os.getenv("ZONES_FILE", DATA / "sample_zones.csv"))

app = FastAPI(title="Urban Mobility Atlas")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@lru_cache
def tables():
    if not TRIPS.exists() and TRIPS.name == "sample_trips.csv":
        sample.make_sample(DATA)
    return mobility.load_trips(TRIPS), mobility.load_zones(ZONES)


@app.get("/api/summary")
def summary():
    trips, _ = tables()
    return {**mobility.summary(trips), "is_sample": TRIPS.name == "sample_trips.csv"}


@app.get("/api/hourly")
def hourly():
    return mobility.hourly(tables()[0])


@app.get("/api/zones")
def zones(hour: int | None = Query(None, ge=0, le=23)):
    return {"zones": mobility.zone_activity(*tables(), hour=hour)}


@app.get("/api/flows")
def flows(top: int = Query(15, ge=1, le=100), airport_only: bool = False):
    return {"flows": mobility.flows(*tables(), top=top, airport_only=airport_only)}
