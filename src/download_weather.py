"""Download daily weather for Zimbabwe from NASA POWER.

NASA POWER is free and needs no key. Its weather comes on the MERRA-2 grid:
squares of 0.5 deg latitude x 0.625 deg longitude (about 55 x 65 km). We
download one file per grid square that touches Zimbabwe, for two periods:

- recent   2015-2025: the weather the model uses
- baseline 1991-2014: used only to work out each square's NORMAL weather for
  each time of year. It ends before all our fire data starts, so comparing a
  week with "normal" never uses information from the future.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\download_weather.py

Files that are already downloaded are skipped, so if anything fails you can
simply run the script again and it continues where it stopped.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
import requests

from clean_fires import PROJECT_DIR, download_border, inside_zimbabwe

PERIODS = {  # name: (start, end, folder)
    "recent": ("20150101", "20251231", PROJECT_DIR / "data" / "raw" / "weather"),
    "baseline": ("19910101", "20141231", PROJECT_DIR / "data" / "raw" / "weather" / "baseline"),
}

# Daily weather variables (names as NASA POWER calls them)
PARAMETERS = {
    "T2M_MAX": "max temperature at 2 m (C)",
    "T2M_MIN": "min temperature at 2 m (C)",
    "RH2M": "mean relative humidity at 2 m (%)",
    "WS2M_MAX": "max wind speed at 2 m (m/s)",
    "PRECTOTCORR": "rainfall (mm/day)",
    "GWETTOP": "topsoil wetness (0 = dry, 1 = saturated)",
    "GWETROOT": "root-zone soil wetness (0 = dry, 1 = saturated)",
}

LAT_STEP, LON_STEP = 0.5, 0.625  # MERRA-2 grid spacing
API_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"

WEATHER_DIR = PERIODS["recent"][2]
BASELINE_DIR = PERIODS["baseline"][2]
GRID_FILE = WEATHER_DIR / "grid_cells.csv"

PARALLEL_DOWNLOADS = 3  # be polite to NASA's free service


def make_grid() -> pd.DataFrame:
    """Grid squares that overlap Zimbabwe.

    We test a 5 x 5 set of points spread over each square (including its
    edges and corners); if any point is inside Zimbabwe, we keep the square.
    """
    lats = np.arange(-23.0, -15.0 + LAT_STEP, LAT_STEP)
    lons = np.arange(25.0, 33.75 + LON_STEP, LON_STEP)
    lat, lon = (a.ravel() for a in np.meshgrid(lats, lons))

    touches = np.zeros(len(lat), dtype=bool)
    offsets = np.linspace(-0.5, 0.5, 5)  # -0.5 = one edge, 0 = centre, 0.5 = other edge
    for dlat in offsets:
        for dlon in offsets:
            touches |= inside_zimbabwe(lon + dlon * LON_STEP, lat + dlat * LAT_STEP)

    grid = pd.DataFrame({"lat": lat, "lon": lon})[touches]
    grid["cell_id"] = [f"{la:.3f}_{lo:.3f}" for la, lo in zip(grid["lat"], grid["lon"])]
    return grid.reset_index(drop=True)


def download_cell(cell_id: str, lat: float, lon: float, start: str, end: str, folder) -> None:
    out_path = folder / f"power_{cell_id}.csv"
    if out_path.exists():
        return

    params = {
        "parameters": ",".join(PARAMETERS),
        "community": "AG",
        "latitude": lat,
        "longitude": lon,
        "start": start,
        "end": end,
        "format": "JSON",
    }
    response = requests.get(API_URL, params=params, timeout=300)
    response.raise_for_status()
    data = response.json()["properties"]["parameter"]

    table = pd.DataFrame(data)
    table.index = pd.to_datetime(table.index, format="%Y%m%d")
    table.index.name = "date"
    table = table.replace(-999.0, np.nan)  # NASA uses -999 for "no data"

    tmp_path = out_path.with_suffix(".csv.part")
    table.to_csv(tmp_path)
    tmp_path.replace(out_path)


def main() -> None:
    download_border()
    for _, _, folder in PERIODS.values():
        folder.mkdir(parents=True, exist_ok=True)

    grid = make_grid()
    grid.to_csv(GRID_FILE, index=False)
    jobs = [(row, period) for period in PERIODS.values() for row in grid.itertuples()]
    print(f"{len(grid)} grid squares touch Zimbabwe. Downloading {len(PERIODS)} periods ({len(jobs)} files)...")

    failed = []
    with ThreadPoolExecutor(max_workers=PARALLEL_DOWNLOADS) as pool:
        futures = {
            pool.submit(download_cell, row.cell_id, row.lat, row.lon, *period): f"{row.cell_id} {period[0][:4]}-{period[1][:4]}"
            for row, period in jobs
        }
        for done, future in enumerate(as_completed(futures), start=1):
            try:
                future.result()
            except Exception as error:
                print(f"FAILED {futures[future]}: {error}")
                failed.append(futures[future])
            if done % 40 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)} files processed")

    print(f"\nDone: {len(jobs) - len(failed)} of {len(jobs)} files downloaded.")
    if failed:
        print("Run the script again to retry the failed squares.")


if __name__ == "__main__":
    main()
