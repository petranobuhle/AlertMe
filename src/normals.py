"""Each weather square's NORMAL weather for each day of the year (1991-2014 average).

Used for "compared with normal" features: e.g. "this week was 3 C hotter than
usual for this square at this time of year".

Why 1991-2014: it ends before our fire data starts (2015), so the normal never
contains information from the weeks we predict. The same normals are used for
training and for live forecasts. Weather services use long fixed periods the same way.

Each day-of-year value is averaged over a 31-day window (+/- 15 days, wrapping
round the year end), so one odd year doesn't make the normal bumpy.
"""

import numpy as np
import pandas as pd

from clean_fires import PROJECT_DIR
from download_weather import BASELINE_DIR, PERIODS
from features import NORMAL_VARIABLES, RAIN_CAP_MM

NORMALS_FILE = PROJECT_DIR / "data" / "processed" / "weather_normals.parquet"
SMOOTH_DAYS = 15  # +/- days averaged around each day of the year
FIRST_PREDICTED_DAY = pd.Timestamp("2015-01-01")


def _day_of_year_366(dates: pd.DatetimeIndex) -> np.ndarray:
    """Day of year on a 366-day calendar (29 Feb = day 60), so leap years line up."""
    return pd.to_datetime({"year": 2000, "month": dates.month, "day": dates.day}).dt.day_of_year.to_numpy()


def make_normals(cell_ids: list[str]) -> pd.DataFrame:
    baseline_end = pd.Timestamp(PERIODS["baseline"][1])
    if baseline_end >= FIRST_PREDICTED_DAY:
        raise ValueError("baseline period must end before the first predicted day (no future information)")

    tables = []
    for cell_id in cell_ids:
        daily = pd.read_csv(BASELINE_DIR / f"power_{cell_id}.csv", parse_dates=["date"], index_col="date")
        daily = daily[NORMAL_VARIABLES]
        if daily.isna().any().any():
            raise ValueError(f"baseline weather for {cell_id} has missing values")
        daily["PRECTOTCORR"] = daily["PRECTOTCORR"].clip(upper=RAIN_CAP_MM)  # same cap as the features

        by_day = daily.groupby(_day_of_year_366(daily.index)).mean().reindex(range(1, 367))
        wrapped = pd.concat([by_day.iloc[-SMOOTH_DAYS:], by_day, by_day.iloc[:SMOOTH_DAYS]])
        smooth = wrapped.rolling(2 * SMOOTH_DAYS + 1, center=True, min_periods=1).mean()
        smooth = smooth.iloc[SMOOTH_DAYS:-SMOOTH_DAYS]
        smooth.index.name = "day_of_year"
        tables.append(smooth.reset_index().assign(cell_id=cell_id))
    return pd.concat(tables, ignore_index=True)


def load_normals(cell_ids: list[str]) -> pd.DataFrame:
    """Load saved normals, building them first if needed (or if squares changed)."""
    if NORMALS_FILE.exists():
        normals = pd.read_parquet(NORMALS_FILE)
        if set(normals["cell_id"]) == set(cell_ids):
            return normals
    normals = make_normals(cell_ids)
    NORMALS_FILE.parent.mkdir(parents=True, exist_ok=True)
    normals.to_parquet(NORMALS_FILE, index=False)
    return normals


def normals_for_days(normals: pd.DataFrame, cell_ids: list[str], days: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    """{variable: array [weather square, day]} of normal values, same shape as the weather arrays."""
    day_numbers = _day_of_year_366(pd.DatetimeIndex(days))
    out = {}
    for name in NORMAL_VARIABLES:
        by_cell = normals.pivot(index="cell_id", columns="day_of_year", values=name).loc[cell_ids]
        out[name] = by_cell[day_numbers].to_numpy()
    return out
