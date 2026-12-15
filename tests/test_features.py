"""Leakage and correctness tests for src/features.py, using tiny made-up data.

Run from the project folder:  .venv\\Scripts\\python.exe -m pytest tests
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from features import DAYS_SINCE_CAP, RAIN_CAP_MM, make_weekly_rows  # noqa: E402

DAYS = pd.date_range("2015-01-01", periods=802, freq="D")
MONDAY = pd.Timestamp("2016-03-07")  # the issue date most tests look at
CENTRE = "2_2"


def make_world(size=5):
    """A size x size block of squares that all share one weather square, with no fires and dry weather."""
    grid = pd.DataFrame(
        [(f"{r}_{c}", r, c, -18.0 + r * 0.1, 30.0 + c * 0.1, "W") for r in range(size) for c in range(size)],
        columns=["cell_id", "row", "col", "lat", "lon", "weather_cell_id"],
    )
    fires = np.zeros((len(grid), len(DAYS)))
    weather = {
        "T2M_MAX": np.full((1, len(DAYS)), 30.0),
        "RH2M": np.full((1, len(DAYS)), 40.0),
        "WS2M_MAX": np.full((1, len(DAYS)), 5.0),
        "PRECTOTCORR": np.zeros((1, len(DAYS))),
        "GWETTOP": np.full((1, len(DAYS)), 0.3),
        "GWETROOT": np.full((1, len(DAYS)), 0.4),
    }
    # the "normal" weather each day (kept inside `weather` for convenience; build() passes it separately)
    weather["normal"] = {
        "T2M_MAX": np.full((1, len(DAYS)), 25.0),
        "RH2M": np.full((1, len(DAYS)), 50.0),
        "PRECTOTCORR": np.full((1, len(DAYS)), 1.0),
        "GWETTOP": np.full((1, len(DAYS)), 0.5),
        "GWETROOT": np.full((1, len(DAYS)), 0.6),
    }
    return grid, fires, weather


def day(date) -> int:
    return DAYS.get_loc(pd.Timestamp(date))


def add_fire(grid, fires, cell_id, date, count=1):
    fires[grid.index[grid["cell_id"] == cell_id][0], day(date)] += count


def build(grid, fires, weather, issue_dates=(MONDAY,)):
    table = make_weekly_rows(DAYS, fires, grid, weather, weather["normal"], ["W"], pd.DatetimeIndex(issue_dates))
    return table.set_index(["week_start", "cell_id"])


def row(table, cell_id=CENTRE, issue_date=MONDAY):
    return table.loc[(pd.Timestamp(issue_date), cell_id)]


# --- fires: the Monday boundary -------------------------------------------------------------


def test_fire_on_monday_is_target_not_feature():
    grid, fires, weather = make_world()
    add_fire(grid, fires, CENTRE, MONDAY)
    r = row(build(grid, fires, weather))
    assert r["fire_next_7d"] == 1 and r["fires_next_7d"] == 1
    assert r["fires_7d"] == 0 and r["fires_90d"] == 0
    assert r["days_since_fire"] == DAYS_SINCE_CAP
    assert r["fires_7d_3x3"] == 0


def test_fire_on_sunday_before_is_feature_not_target():
    grid, fires, weather = make_world()
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=1))
    r = row(build(grid, fires, weather))
    assert r["fires_7d"] == 1 and r["days_since_fire"] == 1
    assert r["fire_next_7d"] == 0


def test_fire_on_following_monday_is_not_in_target():
    grid, fires, weather = make_world()
    add_fire(grid, fires, CENTRE, MONDAY + pd.Timedelta(days=7))
    assert row(build(grid, fires, weather))["fire_next_7d"] == 0


def test_rolling_windows():
    grid, fires, weather = make_world()
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=7), count=2)  # inside 7d
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=8), count=3)  # outside 7d, inside 28d
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=60), count=5)  # only in 90d
    r = row(build(grid, fires, weather))
    assert (r["fires_7d"], r["fires_28d"], r["fires_90d"]) == (2, 5, 10)


# --- weather: the 2-day reporting lag -------------------------------------------------------


def test_weekend_weather_is_not_used():
    grid, fires, weather = make_world()
    for d in (MONDAY - pd.Timedelta(days=2), MONDAY - pd.Timedelta(days=1)):  # Saturday, Sunday
        weather["PRECTOTCORR"][0, day(d)] = 50.0
        weather["T2M_MAX"][0, day(d)] = 99.0
    r = row(build(grid, fires, weather))
    assert r["rain_7d"] == 0 and r["rain_30d"] == 0
    assert r["days_since_rain"] == DAYS_SINCE_CAP
    assert r["tmax_mean_7d"] == pytest.approx(30.0)


def test_friday_weather_is_used():
    grid, fires, weather = make_world()
    friday = MONDAY - pd.Timedelta(days=3)
    weather["PRECTOTCORR"][0, day(friday)] = 20.0
    weather["GWETROOT"][0, day(friday)] = 0.9
    r = row(build(grid, fires, weather))
    assert r["rain_7d"] == 20.0
    assert r["days_since_rain"] == 3
    assert r["soil_root_last"] == pytest.approx(0.9)


def test_rain_is_capped():
    grid, fires, weather = make_world()
    weather["PRECTOTCORR"][0, day(MONDAY - pd.Timedelta(days=4))] = 600.0
    assert row(build(grid, fires, weather))["rain_7d"] == RAIN_CAP_MM


# --- compared with normal -------------------------------------------------------------------


def test_compared_with_normal_is_actual_minus_normal():
    grid, fires, weather = make_world()
    r = row(build(grid, fires, weather))
    assert r["tmax_vs_normal_7d"] == pytest.approx(30 - 25)  # 5 C hotter than usual
    assert r["rh_vs_normal_7d"] == pytest.approx(40 - 50)  # 10 points drier air than usual
    assert r["soil_top_vs_normal_7d"] == pytest.approx(0.3 - 0.5)
    assert r["soil_root_vs_normal"] == pytest.approx(0.4 - 0.6)
    assert r["rain_30d_vs_normal"] == pytest.approx(0 - 30)  # no rain, normal is 1 mm/day
    assert r["rain_365d_vs_normal"] == pytest.approx(0 - 365)


def test_compared_with_normal_ignores_weekend():
    grid, fires, weather = make_world()
    for d in (MONDAY - pd.Timedelta(days=2), MONDAY - pd.Timedelta(days=1)):  # Saturday, Sunday
        weather["T2M_MAX"][0, day(d)] = 99.0
        weather["normal"]["T2M_MAX"][0, day(d)] = -99.0
    assert row(build(grid, fires, weather))["tmax_vs_normal_7d"] == pytest.approx(5.0)


def test_rejects_missing_normal():
    grid, fires, weather = make_world()
    weather["normal"]["GWETTOP"][0, 10] = np.nan
    with pytest.raises(ValueError, match="missing"):
        build(grid, fires, weather)


# --- past years -----------------------------------------------------------------------------


def test_past_years_use_only_earlier_years():
    grid, fires, weather = make_world()
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=365))  # same week last year
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=14))  # earlier this year
    add_fire(grid, fires, CENTRE, MONDAY + pd.Timedelta(days=2))  # this week (the answer)
    r = row(build(grid, fires, weather))
    assert r["past_years_fire_share"] == 1.0  # only one past year exists in the data
    assert r["past_years_mean_fires"] == pytest.approx(1 * 7 / 21)


def test_no_past_year_fire_gives_zero_share():
    grid, fires, weather = make_world()
    add_fire(grid, fires, CENTRE, MONDAY - pd.Timedelta(days=14))
    assert row(build(grid, fires, weather))["past_years_fire_share"] == 0.0


# --- neighbours -----------------------------------------------------------------------------


def test_neighbour_counts():
    grid, fires, weather = make_world(size=5)
    add_fire(grid, fires, "0_0", MONDAY - pd.Timedelta(days=1))
    table = build(grid, fires, weather)
    assert row(table, "2_2")["fires_7d_3x3"] == 0  # 2 squares away: not a direct neighbour
    assert row(table, "2_2")["fires_7d_7x7"] == 1
    assert row(table, "1_1")["fires_7d_3x3"] == 1
    assert row(table, "4_4")["fires_7d_7x7"] == 0  # 4 squares away: outside 7x7


# --- live forecasts and input checks --------------------------------------------------------


def test_live_forecast_has_features_but_no_target():
    grid, fires, weather = make_world()
    next_monday = DAYS[-1] + pd.Timedelta(days=1)
    assert next_monday.day_of_week == 0
    add_fire(grid, fires, CENTRE, DAYS[-1])
    r = row(build(grid, fires, weather, [next_monday]), issue_date=next_monday)
    assert r["fires_7d"] == 1
    assert np.isnan(r["fire_next_7d"])


def test_rejects_non_monday():
    grid, fires, weather = make_world()
    with pytest.raises(ValueError, match="Mondays"):
        build(grid, fires, weather, [MONDAY + pd.Timedelta(days=1)])


def test_rejects_missing_weather():
    grid, fires, weather = make_world()
    weather["RH2M"][0, 100] = np.nan
    with pytest.raises(ValueError, match="missing"):
        build(grid, fires, weather)
