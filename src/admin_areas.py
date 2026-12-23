"""District and province name for each 0.1 degree square, so officers know where an alert is.

Boundaries: geoBoundaries / ZIMSTAT (ADM1 provinces, ADM2 districts), licence CC BY 3.0 IGO.
Built once and saved to data/processed/grid_admin.csv.
"""

import json

import numpy as np
import pandas as pd
import requests
from matplotlib.path import Path as Polygon

from clean_fires import PROJECT_DIR, RAW_DIR
from grid import STEP, load_grid

ADMIN_FILE = PROJECT_DIR / "data" / "processed" / "grid_admin.csv"
API = "https://www.geoboundaries.org/api/current/gbOpen/ZWE/{level}/"


def _boundaries(level: str) -> list[dict]:
    path = RAW_DIR / f"zimbabwe_{level.lower()}_simple.geojson"
    if not path.exists():
        url = requests.get(API.format(level=level), timeout=60).json()["simplifiedGeometryGeoJSON"]
        response = requests.get(url, timeout=300)
        response.raise_for_status()
        path.write_bytes(response.content)
    return json.loads(path.read_text())["features"]


def _name_for_points(features: list[dict], points: np.ndarray) -> np.ndarray:
    """Name of the area each point falls in ('' if none)."""
    names = np.full(len(points), "", dtype=object)
    for feature in features:
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        for polygon in polygons:
            inside = Polygon(polygon[0]).contains_points(points) & (names == "")
            names[inside] = feature["properties"]["shapeName"]
    return names


def _assign(features: list[dict], grid: pd.DataFrame) -> np.ndarray:
    """Use the square's centre; for border squares whose centre is outside, try other points in the square."""
    names = _name_for_points(features, grid[["lon", "lat"]].to_numpy())
    for f_lat in np.linspace(-0.4, 0.4, 5):
        for f_lon in np.linspace(-0.4, 0.4, 5):
            missing = names == ""
            if not missing.any():
                return names
            points = grid.loc[missing, ["lon", "lat"]].to_numpy() + np.array([f_lon, f_lat]) * STEP
            names[missing] = _name_for_points(features, points)

    # Last resort for edge squares the simplified boundary just misses: the nearest area's name
    missing = names == ""
    if missing.any():
        rings, labels = [], []
        for feature in features:
            geometry = feature["geometry"]
            polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
            for polygon in polygons:
                ring = np.array(polygon[0])
                rings.append(ring)
                labels.append(feature["properties"]["shapeName"])
        points = grid.loc[missing, ["lon", "lat"]].to_numpy()
        distances = np.array([[np.min(((ring - point) ** 2).sum(axis=1)) for ring in rings] for point in points])
        names[missing] = np.array(labels, dtype=object)[distances.argmin(axis=1)]
    return names


def load_admin() -> pd.DataFrame:
    """cell_id -> district, province."""
    if not ADMIN_FILE.exists():
        grid = load_grid()
        admin = pd.DataFrame({
            "cell_id": grid["cell_id"],
            "district": _assign(_boundaries("ADM2"), grid),
            "province": _assign(_boundaries("ADM1"), grid),
        })
        ADMIN_FILE.parent.mkdir(parents=True, exist_ok=True)
        admin.to_csv(ADMIN_FILE, index=False)
    return pd.read_csv(ADMIN_FILE, keep_default_na=False)


if __name__ == "__main__":
    admin = load_admin()
    print(f"{admin['district'].nunique()} districts, {admin['province'].nunique()} provinces; "
          f"squares without a district: {(admin['district'] == '').sum()}")
