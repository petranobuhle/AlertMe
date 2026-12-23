"""The locked go/no-go test for AlertMe's fire-risk model.

The saved model (models/random_forest.joblib) and its saved cut-offs are used EXACTLY as they are.
Nothing is trained, tuned or re-set here.

    --period validation : 2022-2023. Must reproduce the known validation results; a dry run that
                          proves this script measures the same thing as src/train_model.py.
    --period test       : 2024-2025, the locked years. Run ONCE. Results are final.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\final_test.py --period validation
    .venv\\Scripts\\python.exe src\\final_test.py --period test

Makes: reports/final_test_<years>_methods.csv, reports/final_test_<years>_rules.csv

THE RULES (fixed and committed before the test years were opened)
--------------------------------------------------------------------------------------------------
Equal-budget comparisons: every method gets as many alerts as "same as last week" raises in the
rows being compared (as in validation). Ties are broken with the same seeded rule as training.
Best simple guess = whichever of "same as past years" / "same as last week" catches more.

  R1  Model catches / best simple guess catches >= 1.05            (both years combined)
  R2  Model catches > best simple guess catches, in EACH year      (2024 alone, 2025 alone)
  R3  Model catches > best simple guess catches, July-October      (both years combined)
  R4  Saved high-risk cut-off: >= 55% of alerts correct AND >= 55% of fire square-weeks caught
  R5  Saved first-fire watch cut-off: >= 25% correct AND better than "same as past years"
      with a watch list of the same size (quiet squares = no fire in the last 28 days)

  Decision:  NO-GO               if R1, R2 or R3 fails
             GO WITH CONDITIONS  if R1-R3 pass but R4 or R5 fails (cut-offs need re-setting)
             GO                  if all pass

Leak check: for several Mondays, the features are rebuilt from scratch using ONLY data up to the
Sunday before (src/forecast.py's build_rows) and must equal the table exactly. This proves that
the history features and "same as past years" use nothing on or after the forecast date.
"""

import argparse
import sys

import numpy as np
import pandas as pd

from build_weekly_table import OUT_FILE as TABLE_FILE
from clean_fires import PROJECT_DIR
from features import FEATURE_COLUMNS
from forecast import build_rows, load_bundle, predict
from train_model import TARGET, baseline_last_week, baseline_past_years, top_n_alerts

PERIODS = {"validation": ("validate", [2022, 2023]), "test": ("test", [2024, 2025])}
R1_MIN_RATIO = 1.05
R4_MIN_CORRECT, R4_MIN_CAUGHT = 55.0, 55.0
R5_MIN_CORRECT = 25.0
FIRE_SEASON = (7, 10)  # July to October

# Known 2022-2023 results (reports/validation_2022_2023*.csv) that the validation run must reproduce
KNOWN_VALIDATION = {
    "alerts": 37_672,
    "caught": {"Model": 23_734, "Same as past years": 21_469, "Same as last week": 20_822},
    "cutoff_alerts": 37_672,
    "cutoff_caught": 23_734,
    "watch_size": 5_000,
    "watch_caught": {"Model": 1_625, "Same as past years": 1_372},
}


def equal_budget(rows: pd.DataFrame, scores: dict[str, np.ndarray]) -> pd.DataFrame:
    """Each method alerts its top-N rows, N = alerts raised by 'same as last week'. Count catches."""
    burned = rows[TARGET].to_numpy() == 1
    n_alerts = int(scores["Same as last week"].sum())
    result = {}
    for name, s in scores.items():
        alerts = top_n_alerts(s, n_alerts)
        result[name] = {"alerts": n_alerts, "fire_weeks": int(burned.sum()), "caught": int((alerts & burned).sum()),
                        "false_alarms": int((alerts & ~burned).sum())}
    table = pd.DataFrame(result).T
    table["caught_%"] = 100 * table["caught"] / table["fire_weeks"]
    return table


def compare(table: pd.DataFrame) -> tuple[str, float]:
    """Best simple guess and model/best catch ratio."""
    best = table.loc[["Same as past years", "Same as last week"], "caught"].idxmax()
    return best, table.loc["Model", "caught"] / table.loc[best, "caught"]


def leak_check(rows: pd.DataFrame, n_mondays: int = 8) -> int:
    """Rebuild features for spread-out Mondays from data up to the Sunday before; must match exactly."""
    mondays = np.sort(rows["week_start"].unique())
    picks = mondays[np.linspace(0, len(mondays) - 1, n_mondays).round().astype(int)]
    for monday in picks:
        rebuilt = build_rows(pd.Timestamp(monday), verbose=False).set_index("cell_id")[FEATURE_COLUMNS]
        stored = rows[rows["week_start"] == monday].set_index("cell_id")[FEATURE_COLUMNS].loc[rebuilt.index]
        pd.testing.assert_frame_equal(rebuilt, stored)
        print(f"  {pd.Timestamp(monday).date()}: features rebuilt from data before this Monday = table  OK")
    return len(picks)


def main() -> None:
    parser = argparse.ArgumentParser(description="AlertMe go/no-go test")
    parser.add_argument("--period", choices=list(PERIODS), required=True)
    period = parser.parse_args().period
    split, years = PERIODS[period]
    label = f"{years[0]}_{years[-1]}"

    rows = pd.read_parquet(TABLE_FILE, filters=[("split", "==", split)])
    assert set(rows["week_start"].dt.year) == set(years), f"expected only {years}"
    bundle = load_bundle()
    print(f"Period: {years[0]}-{years[-1]} ({len(rows):,} square-weeks). Model: {bundle['name']}, "
          f"cut-offs high >= {bundle['alert_cutoff']:.3f}, watch >= {bundle['watch_cutoff']:.3f} (unchanged)")

    print("\nLeak check (history features use only data before each Monday):")
    leak_check(rows)

    scores = {
        "Model": predict(bundle, rows),
        "Same as past years": baseline_past_years(rows),
        "Same as last week": baseline_last_week(rows),
    }
    burned = rows[TARGET].to_numpy() == 1
    rules, methods = [], []

    # R1: both years, equal budget
    overall = equal_budget(rows, scores)
    best, ratio = compare(overall)
    methods.append(overall.assign(rows_compared="all weeks, both years"))
    rules.append(("R1 model / best simple guess catches, both years", ratio, f">= {R1_MIN_RATIO}", ratio >= R1_MIN_RATIO))

    # R2: each year
    for year in years:
        mask = (rows["week_start"].dt.year == year).to_numpy()
        table = equal_budget(rows[mask], {k: v[mask] for k, v in scores.items()})
        year_best, year_ratio = compare(table)
        methods.append(table.assign(rows_compared=f"all weeks, {year}"))
        rules.append((f"R2 model / best simple guess catches, {year}", year_ratio, "> 1", year_ratio > 1))

    # R3: fire season
    mask = rows["month"].between(*FIRE_SEASON).to_numpy()
    season = equal_budget(rows[mask], {k: v[mask] for k, v in scores.items()})
    _, season_ratio = compare(season)
    methods.append(season.assign(rows_compared="July-October, both years"))
    rules.append(("R3 model / best simple guess catches, Jul-Oct", season_ratio, "> 1", season_ratio > 1))

    # R4: saved high-risk cut-off
    high = scores["Model"] >= bundle["alert_cutoff"]
    correct = 100 * (high & burned).sum() / high.sum()
    caught = 100 * (high & burned).sum() / burned.sum()
    rules.append(("R4a high-risk alerts correct %", correct, f">= {R4_MIN_CORRECT}", correct >= R4_MIN_CORRECT))
    rules.append(("R4b fire square-weeks caught %", caught, f">= {R4_MIN_CAUGHT}", caught >= R4_MIN_CAUGHT))

    # R5: saved first-fire watch cut-off vs "same as past years" with the same list size
    quiet = rows[bundle["quiet_column"]].to_numpy() == 0
    watch = quiet & (scores["Model"] >= bundle["watch_cutoff"])
    past_watch = np.zeros(len(rows), dtype=bool)
    past_watch[np.flatnonzero(quiet)[top_n_alerts(scores["Same as past years"][quiet], int(watch.sum()))]] = True
    watch_correct = 100 * (watch & burned).sum() / watch.sum()
    past_correct = 100 * (past_watch & burned).sum() / past_watch.sum()
    rules.append(("R5a watch list correct %", watch_correct, f">= {R5_MIN_CORRECT}", watch_correct >= R5_MIN_CORRECT))
    rules.append(("R5b watch correct % minus same-as-past-years %", watch_correct - past_correct, "> 0",
                  watch_correct > past_correct))

    rules_table = pd.DataFrame(rules, columns=["rule", "value", "needed", "passed"]).set_index("rule")
    methods_table = pd.concat(methods)

    print(f"\nEqual-budget comparison, all weeks (best simple guess: {best}):")
    print(overall.round(1).to_string())
    print("\nJuly-October only:")
    print(season.round(1).to_string())
    print(f"\nSaved cut-offs: {high.sum():,} high-risk alerts, {(high & burned).sum():,} burned; "
          f"watch list {watch.sum():,} squares, {(watch & burned).sum():,} burned; "
          f"same-as-past-years watch list ({past_watch.sum():,}): {(past_watch & burned).sum():,} burned")
    print("\nRules:")
    print(rules_table.round(3).to_string())

    core = rules_table.loc[[r for r in rules_table.index if r.startswith(("R1", "R2", "R3"))], "passed"].all()
    extra = rules_table.loc[[r for r in rules_table.index if r.startswith(("R4", "R5"))], "passed"].all()
    decision = "NO-GO" if not core else ("GO" if extra else "GO WITH CONDITIONS")

    if period == "validation":
        k = KNOWN_VALIDATION
        checks = {
            "equal-budget alerts": (int(overall.loc["Model", "alerts"]), k["alerts"]),
            **{f"{m} catches": (int(overall.loc[m, "caught"]), v) for m, v in k["caught"].items()},
            "cut-off alerts": (int(high.sum()), k["cutoff_alerts"]),
            "cut-off catches": (int((high & burned).sum()), k["cutoff_caught"]),
            "watch list size": (int(watch.sum()), k["watch_size"]),
            "watch catches (model)": (int((watch & burned).sum()), k["watch_caught"]["Model"]),
            "watch catches (past years)": (int((past_watch & burned).sum()), k["watch_caught"]["Same as past years"]),
        }
        print("\nReproduction of known 2022-2023 results:")
        for name, (got, want) in checks.items():
            print(f"  {name:<28} got {got:>7,}  known {want:>7,}  {'OK' if got == want else 'MISMATCH'}")
        if any(got != want for got, want in checks.values()):
            print("\nREPRODUCTION FAILED: this script does not measure the same thing as validation.")
            sys.exit(1)
        print("\nREPRODUCTION OK.")

    print(f"\nDECISION ({years[0]}-{years[-1]}): {decision}")
    rules_table.assign(decision=decision).to_csv(PROJECT_DIR / "reports" / f"final_test_{label}_rules.csv")
    methods_table.to_csv(PROJECT_DIR / "reports" / f"final_test_{label}_methods.csv")
    print(f"Saved reports/final_test_{label}_rules.csv and reports/final_test_{label}_methods.csv")


if __name__ == "__main__":
    main()
