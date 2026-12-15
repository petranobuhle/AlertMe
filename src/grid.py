"""The AlertMe prediction grid: 0.1 degree squares (about 11 x 11 km) over Zimbabwe.

Every square has:
- a `cell_id` like "-17.85_31.05" (the square's centre, lat_lon),
- integer `row` / `col` positions, used to find neighbouring squares,
- `weather_cell_id`: the NASA POWER weather square (55 x 65 km) it takes its weather from.

The grid is built once (about 30 seconds) and saved to data/processed/grid_0p1.csv.
"""

import json

import numpy as np
import pandas as pd

from clean_fires import BORDER_FILE, PROJECT_DIR, download_border, inside_zimbabwe

STEP = 0.1  # degrees
GRID_FILE = PROJECT_DIR / "data" / "processed" / "grid_0p1.csv"
WEATHER_GRID_FILE = PROJECT_DIR / "data" / "raw" / "weather" / "grid_cells.csv"


def square_index(lats, lons) -> tuple[np.ndarray, np.ndarray]:
    """Integer (row, col) of the 0.1 degree square that each point falls in."""
    rows = np.floor(np.asarray(lats) / STEP + 1e-9).astype(int)
    cols = np.floor(np.asarray(lons) / STEP + 1e-9).astype(int)
    return rows, cols


def _border_bounds() -> tuple[float, float, float, float]:
    geometry = json.loads(BORDER_FILE.read_text())["features"][0]["geometry"]
    polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    points = np.vstack([np.array(ring) for polygon in polygons for ring in polygon])
    return points[:, 1].min(), points[:, 1].max(), points[:, 0].min(), points[:, 0].max()


def _nearest_weather_cell(lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    """For each point, the id of the nearest downloaded NASA POWER weather square."""
    weather = pd.read_csv(WEATHER_GRID_FILE)
    lat_scale = np.cos(np.radians(lats.mean()))  # 1 deg of longitude is shorter than 1 deg of latitude
    d2 = (lats[:, None] - weather["lat"].values[None, :]) ** 2 + (
        (lons[:, None] - weather["lon"].values[None, :]) * lat_scale
    ) ** 2
    return weather["cell_id"].values[d2.argmin(axis=1)]


def make_grid() -> pd.DataFrame:
    """All 0.1 degree squares that overlap Zimbabwe (5 x 5 test points per square)."""
    download_border()
    lat_min, lat_max, lon_min, lon_max = _border_bounds()
    row_range = np.arange(square_index(lat_min, 0)[0], square_index(lat_max, 0)[0] + 1)
    col_range = np.arange(square_index(0, lon_min)[1], square_index(0, lon_max)[1] + 1)
    rows, cols = (a.ravel() for a in np.meshgrid(row_range, col_range, indexing="ij"))

    overlaps = np.zeros(len(rows), dtype=bool)
    for f_lat in np.linspace(0, 1, 5):  # 0 = bottom edge, 1 = top edge
        for f_lon in np.linspace(0, 1, 5):
            overlaps |= inside_zimbabwe((cols + f_lon) * STEP, (rows + f_lat) * STEP)

    grid = pd.DataFrame({"row": rows[overlaps], "col": cols[overlaps]})
    grid["lat"] = ((grid["row"] + 0.5) * STEP).round(2)
    grid["lon"] = ((grid["col"] + 0.5) * STEP).round(2)
    grid["cell_id"] = [f"{la:.2f}_{lo:.2f}" for la, lo in zip(grid["lat"], grid["lon"])]
    grid["weather_cell_id"] = _nearest_weather_cell(grid["lat"].values, grid["lon"].values)
    return grid[["cell_id", "row", "col", "lat", "lon", "weather_cell_id"]]


def load_grid() -> pd.DataFrame:
    """Load the saved grid, building it first if needed."""
    if not GRID_FILE.exists():
        GRID_FILE.parent.mkdir(parents=True, exist_ok=True)
        make_grid().to_csv(GRID_FILE, index=False)
    return pd.read_csv(GRID_FILE)


if __name__ == "__main__":
    grid = load_grid()
    print(f"{len(grid):,} squares, {grid['weather_cell_id'].nunique()} weather squares used")
