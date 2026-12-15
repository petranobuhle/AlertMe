"""Turn daily fires + daily weather into one row per (square, week).

This is the single place where model features are computed. The SAME function
is used to build the historical training table and, later, the live forecast
every Monday. Keeping one code path stops training and real use drifting apart.

How time works (all dates are Zimbabwe local dates):

    issue date t = a Monday. The forecast is made Monday morning for Mon-Sun.

    fires    : days  < t        (up to Sunday night; FIRMS is near real time)
    weather  : days  < t - 2    (up to Friday; NASA POWER publishes ~2 days late)
    target   : days in [t, t+7) (the coming Monday to Sunday)

Nothing on or after the issue date ever goes into a feature. tests/test_features.py checks this.

Arrays are shaped [square, day]: row i is one square, column d is one day.
Rolling sums use a cumulative sum C where C[:, d] = total of days before d,
so the sum over days [a, b) is C[:, b] - C[:, a] (fast, no loops over days).
"""

import numpy as np
import pandas as pd

WEATHER_LAG_DAYS = 2  # weather known up to Friday on a Monday
TARGET_DAYS = 7  # predict the coming 7 days
RAIN_CAP_MM = 150.0  # cap daily rain (NASA data has a bad ~600 mm day on 2024-10-15)
RAIN_DAY_MM = 2.0  # a "rain day" has at least this much rain
DAYS_SINCE_CAP = 365  # "days since" values are capped at one year
PAST_YEARS_PAD = 7  # past-year window = target week +/- 7 days

WEATHER_VARIABLES = ["T2M_MAX", "RH2M", "WS2M_MAX", "PRECTOTCORR", "GWETTOP", "GWETROOT"]

# Variables that also get a "normal" (long-term average) to compare with; see src/normals.py
NORMAL_VARIABLES = ["T2M_MAX", "RH2M", "PRECTOTCORR", "GWETTOP", "GWETROOT"]

BASE_FEATURES = [
    # recent fire activity in this square
    "fires_7d", "fires_28d", "fires_90d", "days_since_fire",
    # fires in the surrounding area (centre square included), last 7 days
    "fires_7d_3x3", "fires_7d_7x7",
    # same time of year in earlier years (never the current year)
    "past_years_fire_share", "past_years_mean_fires",
    # weather over the 7 days up to Friday
    "tmax_mean_7d", "rh_mean_7d", "wind_max_7d", "rain_7d", "soil_top_mean_7d", "soil_root_last",
    # dryness build-up
    "rain_30d", "rain_90d", "rain_365d", "days_since_rain",
    # calendar and place
    "week_of_year", "month", "lat", "lon",
]
# "Compared with normal": actual minus this square's usual value for the same days of the year.
# Positive = hotter / more humid / wetter / more rain than usual.
NORMAL_FEATURES = [
    "tmax_vs_normal_7d", "rh_vs_normal_7d", "soil_top_vs_normal_7d", "soil_root_vs_normal",
    "rain_30d_vs_normal", "rain_90d_vs_normal", "rain_365d_vs_normal",
]
FEATURE_COLUMNS = BASE_FEATURES + NORMAL_FEATURES
TARGET_COLUMNS = ["fires_next_7d", "fire_next_7d"]


def _cumsum0(values: np.ndarray) -> np.ndarray:
    """C[:, d] = sum of values[:, :d]. Has one more column than `values`."""
    out = np.zeros((values.shape[0], values.shape[1] + 1))
    np.cumsum(values, axis=1, out=out[:, 1:])
    return out


def _window(cumsum: np.ndarray, start: int, end: int) -> np.ndarray:
    """Sum over days [start, end), or NaN if the window starts before our data."""
    if start < 0:
        return np.full(cumsum.shape[0], np.nan)
    return cumsum[:, end] - cumsum[:, start]


def _last_event_day(events: np.ndarray) -> np.ndarray:
    """L[:, d] = index of the latest day <= d with an event, or -1 if none yet."""
    days = np.arange(events.shape[1])
    return np.maximum.accumulate(np.where(events, days, -1), axis=1)


def _days_since(last_event: np.ndarray, last_known_day: int, issue_day: int) -> np.ndarray:
    """Days from the latest event (on or before last_known_day) to the issue date, capped."""
    if last_known_day < 0:
        return np.full(last_event.shape[0], float(DAYS_SINCE_CAP))
    latest = last_event[:, last_known_day]
    days = np.where(latest >= 0, issue_day - latest, DAYS_SINCE_CAP)
    return np.minimum(days, DAYS_SINCE_CAP).astype(float)


def _box_sum(values: np.ndarray, rows: np.ndarray, cols: np.ndarray, half: int) -> np.ndarray:
    """For each square, the sum of `values` over the (2*half+1) x (2*half+1) block around it."""
    height, width = rows.max() + 1, cols.max() + 1
    image = np.zeros((height, width))
    image[rows, cols] = values
    integral = np.pad(image.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    r0, r1 = np.clip(rows - half, 0, height), np.clip(rows + half + 1, 0, height)
    c0, c1 = np.clip(cols - half, 0, width), np.clip(cols + half + 1, 0, width)
    return integral[r1, c1] - integral[r0, c1] - integral[r1, c0] + integral[r0, c0]


def _check_inputs(days, fire_counts, grid, weather, weather_normal, weather_cell_ids, issue_dates):
    if not (pd.Series(days).diff().dropna() == pd.Timedelta(days=1)).all():
        raise ValueError("`days` must be consecutive daily dates with no gaps")
    if fire_counts.shape != (len(grid), len(days)):
        raise ValueError("fire_counts must be shaped [squares, days]")
    unknown = set(grid["weather_cell_id"]) - set(weather_cell_ids)
    if unknown:
        raise ValueError(f"no weather for weather squares: {sorted(unknown)[:5]}")
    for name in WEATHER_VARIABLES:
        if weather[name].shape != (len(weather_cell_ids), len(days)):
            raise ValueError(f"weather {name} must be shaped [weather squares, days]")
        if np.isnan(weather[name]).any():
            raise ValueError(f"weather {name} has missing values; fix the data before forecasting")
    for name in NORMAL_VARIABLES:
        if weather_normal[name].shape != (len(weather_cell_ids), len(days)):
            raise ValueError(f"weather_normal {name} must be shaped [weather squares, days]")
        if np.isnan(weather_normal[name]).any():
            raise ValueError(f"weather_normal {name} has missing values")
    if (issue_dates.day_of_week != 0).any():
        raise ValueError("issue dates must be Mondays")
    if issue_dates.min() <= days[0] or issue_dates.max() > days[-1] + pd.Timedelta(days=1):
        raise ValueError("each issue date needs data up to the day before it")


def make_weekly_rows(
    days: pd.DatetimeIndex,
    fire_counts: np.ndarray,
    grid: pd.DataFrame,
    weather: dict[str, np.ndarray],
    weather_normal: dict[str, np.ndarray],
    weather_cell_ids: list[str],
    issue_dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Build one row per (square, issue Monday): features, plus the target when it is known.

    days             : consecutive daily dates covered by the arrays
    fire_counts      : [square, day] number of clean fire detections
    grid             : one row per square (same order as fire_counts), from grid.load_grid()
    weather          : {variable: [weather square, day]} for WEATHER_VARIABLES
    weather_normal   : {variable: [weather square, day]} normal value for each day, for NORMAL_VARIABLES
                       (from normals.normals_for_days; must come from years before the data)
    weather_cell_ids : weather square id for each row of the weather arrays
    issue_dates      : the Mondays to build rows for

    The target is NaN when the coming week is not fully in the data (e.g. a live forecast).
    """
    days = pd.DatetimeIndex(days)
    issue_dates = pd.DatetimeIndex(issue_dates)
    _check_inputs(days, fire_counts, grid, weather, weather_normal, weather_cell_ids, issue_dates)

    n_days = len(days)
    rows = (grid["row"] - grid["row"].min()).to_numpy()
    cols = (grid["col"] - grid["col"].min()).to_numpy()
    to_weather = pd.Index(weather_cell_ids).get_indexer(grid["weather_cell_id"])

    fire_c = _cumsum0(fire_counts)
    fire_last = _last_event_day(fire_counts > 0)

    rain = np.minimum(weather["PRECTOTCORR"], RAIN_CAP_MM)
    rain_c = _cumsum0(rain)
    rain_last = _last_event_day(rain >= RAIN_DAY_MM)
    tmax_c = _cumsum0(weather["T2M_MAX"])
    rh_c = _cumsum0(weather["RH2M"])
    soil_top_c = _cumsum0(weather["GWETTOP"])
    normal_c = {name: _cumsum0(weather_normal[name]) for name in ["T2M_MAX", "RH2M", "PRECTOTCORR", "GWETTOP"]}

    weekly_tables = []
    for issue_date in issue_dates:
        t = days.get_loc(issue_date) if issue_date <= days[-1] else n_days  # day index of Monday
        w_end = t - WEATHER_LAG_DAYS  # weather window ends before this day (Saturday)
        f = {}

        # recent fire activity: days [t - k, t)
        for k in (7, 28, 90):
            f[f"fires_{k}d"] = _window(fire_c, t - k, t)
        f["days_since_fire"] = _days_since(fire_last, t - 1, t)
        f["fires_7d_3x3"] = _box_sum(np.nan_to_num(f["fires_7d"]), rows, cols, half=1)
        f["fires_7d_7x7"] = _box_sum(np.nan_to_num(f["fires_7d"]), rows, cols, half=3)
        if t < 7:
            f["fires_7d_3x3"][:] = np.nan
            f["fires_7d_7x7"][:] = np.nan

        # same time of year in earlier years: target week +/- PAST_YEARS_PAD days, shifted back k years
        any_fire, counts = [], []
        k = 1
        while t - 365 * k - PAST_YEARS_PAD >= 0:
            start = t - 365 * k - PAST_YEARS_PAD
            end = t - 365 * k + TARGET_DAYS + PAST_YEARS_PAD
            window = fire_c[:, end] - fire_c[:, start]
            any_fire.append(window > 0)
            counts.append(window * TARGET_DAYS / (end - start))  # fires per 7 days
            k += 1
        f["past_years_fire_share"] = np.mean(any_fire, axis=0) if any_fire else np.full(len(grid), np.nan)
        f["past_years_mean_fires"] = np.mean(counts, axis=0) if counts else np.full(len(grid), np.nan)

        # weather, per weather square, then copied to each 0.1 degree square inside it
        w = {
            "tmax_mean_7d": _window(tmax_c, w_end - 7, w_end) / 7,
            "rh_mean_7d": _window(rh_c, w_end - 7, w_end) / 7,
            "wind_max_7d": weather["WS2M_MAX"][:, max(w_end - 7, 0):w_end].max(axis=1)
            if w_end - 7 >= 0 else np.full(len(weather_cell_ids), np.nan),
            "rain_7d": _window(rain_c, w_end - 7, w_end),
            "soil_top_mean_7d": _window(soil_top_c, w_end - 7, w_end) / 7,
            "soil_root_last": weather["GWETROOT"][:, w_end - 1]
            if w_end >= 1 else np.full(len(weather_cell_ids), np.nan),
            "rain_30d": _window(rain_c, w_end - 30, w_end),
            "rain_90d": _window(rain_c, w_end - 90, w_end),
            "rain_365d": _window(rain_c, w_end - 365, w_end),
            "days_since_rain": _days_since(rain_last, w_end - 1, t),
        }

        # compared with normal: actual minus the normal for exactly the same days
        def normal_mean_7d(name):
            return _window(normal_c[name], w_end - 7, w_end) / 7

        w["tmax_vs_normal_7d"] = w["tmax_mean_7d"] - normal_mean_7d("T2M_MAX")
        w["rh_vs_normal_7d"] = w["rh_mean_7d"] - normal_mean_7d("RH2M")
        w["soil_top_vs_normal_7d"] = w["soil_top_mean_7d"] - normal_mean_7d("GWETTOP")
        w["soil_root_vs_normal"] = w["soil_root_last"] - (
            weather_normal["GWETROOT"][:, w_end - 1] if w_end >= 1 else np.nan
        )
        for k in (30, 90, 365):
            w[f"rain_{k}d_vs_normal"] = w[f"rain_{k}d"] - _window(normal_c["PRECTOTCORR"], w_end - k, w_end)
        for name, values in w.items():
            f[name] = values[to_weather]

        f["week_of_year"] = np.full(len(grid), issue_date.isocalendar().week, dtype=float)
        f["month"] = np.full(len(grid), issue_date.month, dtype=float)
        f["lat"] = grid["lat"].to_numpy(dtype=float)
        f["lon"] = grid["lon"].to_numpy(dtype=float)

        # target: fires in days [t, t + 7), only if that whole week is in the data
        if t + TARGET_DAYS <= n_days:
            fires_next = fire_c[:, t + TARGET_DAYS] - fire_c[:, t]
            target = {"fires_next_7d": fires_next, "fire_next_7d": (fires_next > 0).astype(float)}
        else:
            target = {name: np.full(len(grid), np.nan) for name in TARGET_COLUMNS}

        table = pd.DataFrame({name: f[name] for name in FEATURE_COLUMNS}, dtype="float32")
        for name, values in target.items():
            table[name] = values.astype("float32")
        table.insert(0, "week_start", issue_date)
        table.insert(0, "cell_id", grid["cell_id"].to_numpy())
        weekly_tables.append(table)

    return pd.concat(weekly_tables, ignore_index=True)
