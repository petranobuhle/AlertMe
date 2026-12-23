"""Build the weekly training table: one row per 0.1 degree square per week (2015-2025).

Each row answers: "On this Monday, in this square, using only what we knew then,
was there a fire in the next 7 days?" Features come from src/features.py.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\build_weekly_table.py

Needs: data/processed/fires_clean.csv (src/clean_fires.py)
       data/raw/weather/ and data/raw/weather/baseline/ (src/download_weather.py)
Makes: data/processed/weekly_table.parquet
"""

import time

import numpy as np
import pandas as pd

from features import FEATURE_COLUMNS, TARGET_DAYS, WEATHER_VARIABLES, make_weekly_rows
from grid import WEATHER_GRID_FILE, load_grid, square_index
from clean_fires import OUT_FILE as FIRES_FILE, PROJECT_DIR
from normals import load_normals, normals_for_days

FIRST_DAY, LAST_DAY = "2015-01-01", "2025-12-31"  # the period covered by both fires and weather
OUT_FILE = PROJECT_DIR / "data" / "processed" / "weekly_table.parquet"

# Which years each part of the modelling uses. 2015 has no history yet, so it is warm-up only.
# The test years are locked: only looked at once, for the final go/no-go evaluation.
SPLITS = {"warmup": [2015], "train": range(2016, 2022), "validate": [2022, 2023], "test": [2024, 2025]}


def count_fires(fires: pd.DataFrame, grid: pd.DataFrame, days: pd.DatetimeIndex, verbose: bool = True) -> np.ndarray:
    """Clean fires (latitude, longitude, date_local) -> array [square, day] of detection counts."""
    day_index = days.get_indexer(pd.to_datetime(fires["date_local"]))
    rows, cols = square_index(fires["latitude"], fires["longitude"])
    square_position = pd.Series(np.arange(len(grid)), index=pd.MultiIndex.from_arrays([grid["row"], grid["col"]]))
    square = square_position.reindex(pd.MultiIndex.from_arrays([rows, cols])).to_numpy()

    outside_dates = day_index < 0
    outside_grid = np.isnan(square)
    if verbose:
        print(f"  dropped {outside_dates.sum():,} outside {days[0].date()}..{days[-1].date()}, "
              f"{outside_grid.sum():,} outside the grid")
    if outside_grid.sum() > 0.001 * max(len(fires), 1):
        raise RuntimeError("Too many fires fall outside the grid: check grid.py")

    keep = ~outside_dates & ~outside_grid
    counts = np.zeros((len(grid), len(days)))
    np.add.at(counts, (square[keep].astype(int), day_index[keep]), 1)
    return counts


def load_fire_counts(grid: pd.DataFrame, days: pd.DatetimeIndex) -> np.ndarray:
    """The cleaned archive file -> array [square, day] of detection counts."""
    fires = pd.read_csv(FIRES_FILE, usecols=["latitude", "longitude", "date_local"])
    print(f"Clean fires loaded: {len(fires):,}")
    return count_fires(fires, grid, days)


def load_weather(days: pd.DatetimeIndex, folders=None, verbose: bool = True) -> tuple[dict[str, np.ndarray], list[str]]:
    """NASA POWER files -> {variable: array [weather square, day]}.

    `folders`: where to look for power_<cell>.csv files. Files for the same square from
    several folders are joined (e.g. the 2015-2025 archive + this year's live download).
    """
    folders = folders or [WEATHER_GRID_FILE.parent]
    cell_ids = pd.read_csv(WEATHER_GRID_FILE)["cell_id"].tolist()
    stacks = {name: [] for name in WEATHER_VARIABLES}
    for cell_id in cell_ids:
        parts = [pd.read_csv(folder / f"power_{cell_id}.csv", parse_dates=["date"], index_col="date")
                 for folder in folders if (folder / f"power_{cell_id}.csv").exists()]
        table = pd.concat(parts)
        table = table[~table.index.duplicated(keep="last")].sort_index()
        table = table.reindex(days)  # missing days become NaN, which features.py rejects loudly
        for name in WEATHER_VARIABLES:
            stacks[name].append(table[name].to_numpy())
    if verbose:
        print(f"Weather loaded: {len(cell_ids)} weather squares x {len(days):,} days")
    return {name: np.vstack(values) for name, values in stacks.items()}, cell_ids


def split_for_year(year: int) -> str:
    return next(name for name, years in SPLITS.items() if year in years)


def check_and_report(table: pd.DataFrame, fire_counts: np.ndarray, days, issue_dates, n_squares: int) -> None:
    """Fail loudly if the table is wrong; print a short summary."""
    assert not table.duplicated(["cell_id", "week_start"]).any(), "duplicate (square, week) rows"
    assert len(table) == n_squares * len(issue_dates), "row count != squares x weeks"

    first, last = days.get_loc(issue_dates[0]), days.get_loc(issue_dates[-1]) + TARGET_DAYS
    assert table["fires_next_7d"].sum() == fire_counts[:, first:last].sum(), "target total != fires in period"
    assert table["fire_next_7d"].notna().all(), "every historical week should have a known target"

    print(f"\nRows: {len(table):,} = {n_squares:,} squares x {len(issue_dates)} weeks "
          f"({issue_dates[0].date()} to {issue_dates[-1].date()})")

    missing = table[FEATURE_COLUMNS].isna().groupby(table["split"], observed=True).mean()
    missing = missing.loc[:, missing.any()]
    print("\nShare of missing values (expected only during warm-up, while history builds up):")
    print((100 * missing).round(1).astype(str).add("%").to_string() if not missing.empty else "  none")

    by_year = table.groupby(table["week_start"].dt.year).agg(
        split=("split", "first"),
        fire_rate_all_year=("fire_next_7d", "mean"),
        fire_rate_jul_oct=("fire_next_7d", lambda s: s[table.loc[s.index, "month"].between(7, 10)].mean()),
    )
    print("\nShare of square-weeks with a fire in the next 7 days:")
    print(by_year.round(3).to_string())


def main() -> None:
    start = time.time()
    days = pd.date_range(FIRST_DAY, LAST_DAY, freq="D")
    grid = load_grid()
    print(f"Grid: {len(grid):,} squares of 0.1 degrees")

    fire_counts = load_fire_counts(grid, days)
    weather, weather_cell_ids = load_weather(days)
    weather_normal = normals_for_days(load_normals(weather_cell_ids), weather_cell_ids, days)
    print("Normal weather (1991-2014 average for each day of the year) loaded")

    # Every Monday whose full target week (Mon-Sun) is inside the data
    issue_dates = pd.date_range(days[1], days[-1] - pd.Timedelta(days=TARGET_DAYS - 1), freq="W-MON")
    print(f"Building rows for {len(issue_dates)} Mondays...")
    table = make_weekly_rows(days, fire_counts, grid, weather, weather_normal, weather_cell_ids, issue_dates)
    table["split"] = pd.Categorical(table["week_start"].dt.year.map(split_for_year), categories=list(SPLITS))

    check_and_report(table, fire_counts, days, issue_dates, len(grid))

    table.to_parquet(OUT_FILE, index=False)
    size_mb = OUT_FILE.stat().st_size / 1e6
    print(f"\nSaved {OUT_FILE.relative_to(PROJECT_DIR)} ({size_mb:.0f} MB) in {time.time() - start:.0f} s")


if __name__ == "__main__":
    main()
