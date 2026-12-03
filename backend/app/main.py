"""FastAPI service for the mobility atlas."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from . import mobility, sample

DATA = Path(__file__).resolve().parents[1] / "data"
TRIPS = Path(os.getenv("TRIPS_FILE") or DATA / "sample_trips.csv")
ZONES = Path(os.getenv("ZONES_FILE") or DATA / "sample_zones.csv")
AGGREGATES = os.getenv("AGGREGATES_DIR")  # folder written by scripts/aggregate_trips.py; replaces TRIPS_FILE
IS_SAMPLE = not AGGREGATES and TRIPS.name == "sample_trips.csv"

app = FastAPI(title="Urban Mobility Atlas")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@lru_cache
def tables():
    if AGGREGATES:
        return mobility.load_aggregates(Path(AGGREGATES)), mobility.load_zones(ZONES)
    if not TRIPS.exists() and IS_SAMPLE:
        sample.make_sample(DATA)
    return mobility.aggregate(mobility.load_trips(TRIPS)), mobility.load_zones(ZONES)


@app.get("/api/summary")
def summary():
    return {**mobility.summary(tables()[0]), "is_sample": IS_SAMPLE}


@app.get("/api/hourly")
def hourly():
    return mobility.hourly(tables()[0])


@app.get("/api/zones")
def zones(hour: int | None = Query(None, ge=0, le=23)):
    return {"zones": mobility.zone_activity(*tables(), hour=hour)}


@app.get("/api/flows")
def flows(top: int = Query(15, ge=1, le=100), airport_only: bool = False):
    return {"flows": mobility.flows(*tables(), top=top, airport_only=airport_only)}
