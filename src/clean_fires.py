"""Clean the raw VIIRS fire detections for Zimbabwe (2015-2025).

Steps: combine all yearly files, keep vegetation fires, drop low-confidence
detections, keep points inside Zimbabwe's border, add Zimbabwe local time,
save to data/processed.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\clean_fires.py

Border data: geoBoundaries / ZIMSTAT, licence CC BY 3.0 IGO.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from matplotlib.path import Path as Polygon

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
YEARS = range(2015, 2026)  # 2015 up to and including 2025
BORDER_FILE = RAW_DIR / "zimbabwe_border.geojson"
OUT_FILE = PROJECT_DIR / "data" / "processed" / "fires_clean.csv"

BORDER_API = "https://www.geoboundaries.org/api/current/gbOpen/ZWE/ADM0/"
LOCAL_TIMEZONE = "Africa/Harare"


def download_border() -> None:
    """Download Zimbabwe's border once and keep it in data/raw."""
    if BORDER_FILE.exists():
        return
    print("Downloading Zimbabwe border...")
    info = requests.get(BORDER_API, timeout=60).json()
    geojson = requests.get(info["gjDownloadURL"], timeout=300)
    geojson.raise_for_status()
    BORDER_FILE.write_bytes(geojson.content)


def inside_zimbabwe(lons: np.ndarray, lats: np.ndarray) -> np.ndarray:
    """Return True for each point that lies inside Zimbabwe's border."""
    geometry = json.loads(BORDER_FILE.read_text())["features"][0]["geometry"]
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]

    points = np.column_stack([lons, lats])
    inside = np.zeros(len(points), dtype=bool)
    for outer_ring, *holes in polygons:
        in_this = Polygon(outer_ring).contains_points(points)
        for hole in holes:
            in_this &= ~Polygon(hole).contains_points(points)
        inside |= in_this
    return inside


def report(step: str, before: int, after: int) -> None:
    print(f"{step:<32} removed {before - after:>9,}   remaining {after:>9,}")


def main() -> None:
    yearly_files = [RAW_DIR / f"firms_viirs-snpp_{year}_zimbabwe.csv" for year in YEARS]
    fires = pd.concat([pd.read_csv(file) for file in yearly_files], ignore_index=True)
    print(f"Loaded {len(yearly_files)} yearly files: {len(fires):,} rows\n")

    before = len(fires)
    fires = fires[fires["type"] == 0]
    report("Keep vegetation fires (type 0)", before, len(fires))

    before = len(fires)
    fires = fires[fires["confidence"] != "l"]
    report("Remove low confidence", before, len(fires))

    download_border()
    before = len(fires)
    fires = fires[inside_zimbabwe(fires["longitude"].values, fires["latitude"].values)]
    report("Keep points inside Zimbabwe", before, len(fires))

    time_text = fires["acq_time"].astype(str).str.zfill(4)
    utc = pd.to_datetime(fires["acq_date"] + " " + time_text, format="%Y-%m-%d %H%M", utc=True)
    fires["datetime_local"] = utc.dt.tz_convert(LOCAL_TIMEZONE)
    fires["date_local"] = fires["datetime_local"].dt.date

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    fires.to_csv(OUT_FILE, index=False)
    print(f"\nSaved {len(fires):,} clean fires to {OUT_FILE.relative_to(PROJECT_DIR)}")

    print("\nClean fires per year (Zimbabwe local date):")
    print(fires["datetime_local"].dt.year.value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
