"""Fetch recent data for the weekly forecast.

Fires  : NASA FIRMS area API (needs FIRMS_MAP_KEY in .env), VIIRS on NOAA-20.
         Science-quality "SP" data where it exists (has a `type` column), live "NRT" after that.
Weather: NASA POWER, the same 138 weather squares as the archive.

Why NOAA-20: the model was trained on VIIRS S-NPP, whose live feed ended on 2 Nov 2026.
NOAA-20 carries the same VIIRS sensor. From SWITCH_DATE on, every fire comes from NOAA-20;
src/check_satellite_switch.py measures whether the model still works after such a switch.
"""

import io
import os

import pandas as pd
import requests
from dotenv import load_dotenv

from clean_fires import PROJECT_DIR
from download_weather import download_cell
from grid import WEATHER_GRID_FILE

FIRMS_API = "https://firms.modaps.eosdis.nasa.gov/api"
LIVE_SATELLITE = "VIIRS_NOAA20"
SWITCH_DATE = pd.Timestamp("2026-01-01")  # local dates before: archive S-NPP; from here: LIVE_SATELLITE
ARCHIVE_LAST_DAY = pd.Timestamp("2025-12-31")  # last day of our yearly fire and weather files
BBOX = "25.1,-22.5,33.1,-15.5"  # west,south,east,north: Zimbabwe plus a small margin
CHUNK_DAYS = 5  # the FIRMS area API returns at most a few days per request

LIVE_DIR = PROJECT_DIR / "data" / "raw" / "live"
LIVE_FIRES_DIR = LIVE_DIR / "fires"
LIVE_WEATHER_DIR = LIVE_DIR / "weather"


def firms_key() -> str:
    load_dotenv(PROJECT_DIR / ".env")
    key = os.environ.get("FIRMS_MAP_KEY", "").strip()
    if not key:
        raise RuntimeError("FIRMS_MAP_KEY is missing from .env (get a free key at firms.modaps.eosdis.nasa.gov)")
    return key


def firms_availability(key: str) -> dict[str, tuple[pd.Timestamp, pd.Timestamp]]:
    """{source: (first date, last date)} for every FIRMS source."""
    response = requests.get(f"{FIRMS_API}/data_availability/csv/{key}/ALL", timeout=60)
    response.raise_for_status()
    table = pd.read_csv(io.StringIO(response.text))
    return {row.data_id: (pd.Timestamp(row.min_date), pd.Timestamp(row.max_date)) for row in table.itertuples()}


def _fetch_chunk(key: str, source: str, start: pd.Timestamp, n_days: int, use_cache: bool) -> pd.DataFrame:
    path = LIVE_FIRES_DIR / f"{source}_{start:%Y-%m-%d}_{n_days}d.csv"
    if use_cache and path.exists():
        return pd.read_csv(path)
    url = f"{FIRMS_API}/area/csv/{key}/{source}/{BBOX}/{n_days}/{start:%Y-%m-%d}"
    response = requests.get(url, timeout=180)
    response.raise_for_status()
    if not response.text.startswith("latitude"):
        raise RuntimeError(f"FIRMS returned an error for {source} {start.date()}: {response.text[:200]}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text)
    return pd.read_csv(io.StringIO(response.text))


def fetch_fires(start, end, satellite: str = LIVE_SATELLITE, verbose: bool = True) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Raw detections with UTC acq_date in [start, end], and the last UTC day FIRMS has data for.

    SP chunks are cached for good; NRT chunks are fetched again every run because NASA
    keeps updating them (and later replaces them with SP).
    """
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    key = firms_key()
    available = firms_availability(key)
    sp_first, sp_last = available[f"{satellite}_SP"]
    nrt_first, nrt_last = available[f"{satellite}_NRT"]
    if start < sp_first:
        raise RuntimeError(f"{satellite} has no data before {sp_first.date()}")
    if sp_last + pd.Timedelta(days=1) < nrt_first and end > sp_last:
        raise RuntimeError(f"{satellite} has a gap between SP ({sp_last.date()}) and NRT ({nrt_first.date()})")

    parts, day = [], start
    while day <= min(end, nrt_last):
        source, last = (f"{satellite}_SP", sp_last) if day <= sp_last else (f"{satellite}_NRT", nrt_last)
        n_days = min(CHUNK_DAYS, (min(end, last) - day).days + 1)
        parts.append(_fetch_chunk(key, source, day, n_days, use_cache=source.endswith("_SP")))
        day += pd.Timedelta(days=n_days)

    fires = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if len(fires):
        acq = pd.to_datetime(fires["acq_date"])
        fires = fires[(acq >= start) & (acq <= end)].drop_duplicates()
    if verbose:
        print(f"  {satellite}: {len(fires):,} raw detections {start.date()}..{min(end, nrt_last).date()} "
              f"({len(parts)} requests); FIRMS has data up to {nrt_last.date()}")
    return fires, nrt_last


def _weather_file_ok(path, need_until: pd.Timestamp) -> bool:
    if not path.exists():
        return False
    table = pd.read_csv(path, parse_dates=["date"], index_col="date")
    complete = table.dropna()
    return len(complete) > 0 and complete.index.max() >= need_until


def fetch_weather(start, end, need_until, verbose: bool = True):
    """Download NASA POWER weather for [start, end] for every weather square into LIVE_WEATHER_DIR.

    A square is downloaded again only if its file doesn't reach `need_until` yet.
    NASA marks days it hasn't published with -999; those become empty (NaN) values.
    """
    start, end, need_until = pd.Timestamp(start), pd.Timestamp(end), pd.Timestamp(need_until)
    LIVE_WEATHER_DIR.mkdir(parents=True, exist_ok=True)
    cells = pd.read_csv(WEATHER_GRID_FILE)
    fetched = 0
    for cell in cells.itertuples():
        path = LIVE_WEATHER_DIR / f"power_{cell.cell_id}.csv"
        if _weather_file_ok(path, need_until):
            continue
        path.unlink(missing_ok=True)
        download_cell(cell.cell_id, cell.lat, cell.lon, f"{start:%Y%m%d}", f"{end:%Y%m%d}", LIVE_WEATHER_DIR)
        fetched += 1
    if verbose:
        print(f"  weather: downloaded {fetched} of {len(cells)} squares ({start.date()}..{end.date()})")
    return LIVE_WEATHER_DIR
