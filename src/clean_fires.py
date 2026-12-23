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


STATIC_SOURCES_FILE = PROJECT_DIR / "data" / "processed" / "static_sources.csv"
BOX = 0.01  # static-source boxes are 0.01 degrees (about 1 km)


def report(step: str, before: int, after: int) -> None:
    print(f"{step:<32} removed {before - after:>9,}   remaining {after:>9,}")


def _box_keys(lats, lons) -> np.ndarray:
    """One whole number per 0.01 degree box, so boxes can be compared quickly."""
    box_lat = np.floor(np.asarray(lats, dtype=float) / BOX + 1e-9).astype(np.int64)
    box_lon = np.floor(np.asarray(lons, dtype=float) / BOX + 1e-9).astype(np.int64)
    return box_lat * 1_000_000 + box_lon


def static_source_boxes() -> np.ndarray:
    """Boxes where the archive marked detections as static heat sources (type 2: mines, factories...).

    Live (NRT) data has no `type` column, so we remove live detections at these places instead.
    Built once from the 2015-2025 archive files and saved.
    """
    if not STATIC_SOURCES_FILE.exists():
        files = [RAW_DIR / f"firms_viirs-snpp_{year}_zimbabwe.csv" for year in YEARS]
        archive = pd.concat([pd.read_csv(f, usecols=["latitude", "longitude", "type"]) for f in files])
        static = archive[archive["type"] == 2]
        keys = np.unique(_box_keys(static["latitude"], static["longitude"]))
        STATIC_SOURCES_FILE.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"box_key": keys}).to_csv(STATIC_SOURCES_FILE, index=False)
    return pd.read_csv(STATIC_SOURCES_FILE)["box_key"].to_numpy()


def near_static_source(lats, lons, boxes: np.ndarray) -> np.ndarray:
    """True if a point is in, or right next to (about 1 km), a known static-source box."""
    keys = _box_keys(lats, lons)
    near = np.zeros(len(keys), dtype=bool)
    for d_lat in (-1, 0, 1):
        for d_lon in (-1, 0, 1):
            near |= np.isin(keys + d_lat * 1_000_000 + d_lon, boxes)
    return near


def clean_detections(fires: pd.DataFrame, static_boxes: np.ndarray | None = None, verbose: bool = True) -> pd.DataFrame:
    """The cleaning rules used for training AND for live forecasts.

    1. Vegetation fires only: `type == 0` when the data has a type column, otherwise
       remove detections at known static heat sources (`static_boxes`).
    2. Remove low-confidence detections.
    3. Keep points inside Zimbabwe.
    4. Add Zimbabwe local time (`datetime_local`, `date_local`).
    """
    say = report if verbose else (lambda *args: None)

    before = len(fires)
    has_type = fires["type"].notna().to_numpy() if "type" in fires.columns else np.zeros(len(fires), dtype=bool)
    keep = np.zeros(len(fires), dtype=bool)
    if has_type.any():
        keep[has_type] = fires.loc[has_type, "type"].to_numpy() == 0
    if (~has_type).any():
        if static_boxes is None:
            raise ValueError("some rows have no 'type': pass static_boxes to remove mines/factories")
        no_type = fires.loc[~has_type]
        keep[~has_type] = ~near_static_source(no_type["latitude"], no_type["longitude"], static_boxes)
    fires = fires[keep]
    say("Keep vegetation fires", before, len(fires))

    before = len(fires)
    fires = fires[fires["confidence"] != "l"]
    say("Remove low confidence", before, len(fires))

    download_border()
    before = len(fires)
    fires = fires[inside_zimbabwe(fires["longitude"].values, fires["latitude"].values)].copy()
    say("Keep points inside Zimbabwe", before, len(fires))

    time_text = fires["acq_time"].astype(str).str.zfill(4)
    utc = pd.to_datetime(fires["acq_date"].astype(str) + " " + time_text, format="%Y-%m-%d %H%M", utc=True)
    fires["datetime_local"] = utc.dt.tz_convert(LOCAL_TIMEZONE)
    fires["date_local"] = fires["datetime_local"].dt.date
    return fires


def main() -> None:
    yearly_files = [RAW_DIR / f"firms_viirs-snpp_{year}_zimbabwe.csv" for year in YEARS]
    fires = pd.concat([pd.read_csv(file) for file in yearly_files], ignore_index=True)
    print(f"Loaded {len(yearly_files)} yearly files: {len(fires):,} rows\n")

    fires = clean_detections(fires)

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    fires.to_csv(OUT_FILE, index=False)
    print(f"\nSaved {len(fires):,} clean fires to {OUT_FILE.relative_to(PROJECT_DIR)}")

    print("\nClean fires per year (Zimbabwe local date):")
    print(fires["datetime_local"].dt.year.value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
