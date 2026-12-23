"""Train Random Forest fire-risk models and compare them with two simple baselines.

Two forests with identical settings are compared:
    old features                 : fire history + raw weather
    + compared with normal       : the same, plus "this week vs this square's usual weather"

Data use (fixed in src/build_weekly_table.py):
    train    2016-2021 : the model learns from these years
    validate 2022-2023 : we compare methods on these years (the model has never seen them)
    test     2024-2025 : NOT loaded here. Kept locked for the final go/no-go test.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\train_model.py

Makes: models/random_forest.joblib (the KEEP_MODEL forest, saved with its feature list),
       reports/validation_2022_2023.csv, reports/validation_2022_2023_first_fires.csv
"""

import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score

from build_weekly_table import OUT_FILE as TABLE_FILE
from clean_fires import PROJECT_DIR
from features import BASE_FEATURES, FEATURE_COLUMNS

TARGET = "fire_next_7d"
MODEL_FILE = PROJECT_DIR / "models" / "random_forest.joblib"
REPORT_FILE = PROJECT_DIR / "reports" / "validation_2022_2023.csv"
FIRST_FIRES_FILE = PROJECT_DIR / "reports" / "validation_2022_2023_first_fires.csv"
QUIET_DAYS_COLUMN = "fires_28d"  # a "quiet" square had no fire in the last 28 days
WATCH_LIST_SIZE = 5_000  # first-fire watch list: about 50 quiet squares per week over 2 years
SEED = 42

# The forests to compare: name -> feature columns
FORESTS = {"RF old features": BASE_FEATURES, "RF + compared with normal": FEATURE_COLUMNS}
# The forest that gets saved. "compared with normal" added nothing on 2022-2023, so we keep the
# simpler one: fewer inputs means fewer things that can break when it runs every week.
KEEP_MODEL = "RF old features"


# ---------------------------------------------------------------------------------------------
# Step 1: load ONLY train and validate rows. The `filters` option makes pyarrow skip the test
# rows while reading the file, so 2024-2025 never even enter memory.
# ---------------------------------------------------------------------------------------------
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    table = pd.read_parquet(TABLE_FILE, filters=[("split", "in", ["train", "validate"])])
    assert not table["week_start"].dt.year.isin([2024, 2025]).any(), "test years must not be loaded"
    train = table[table["split"] == "train"]
    validate = table[table["split"] == "validate"]
    return train, validate


# ---------------------------------------------------------------------------------------------
# Step 2: the two baselines. Each one gives every row a "risk score"; higher = more likely fire.
# ---------------------------------------------------------------------------------------------
def baseline_past_years(rows: pd.DataFrame) -> np.ndarray:
    """'Same as this week in past years': share of earlier years this square burned at this time."""
    return rows["past_years_fire_share"].fillna(0).to_numpy()


def baseline_last_week(rows: pd.DataFrame) -> np.ndarray:
    """'Same as last week': alert if the square had at least one fire in the last 7 days."""
    return (rows["fires_7d"] > 0).astype(float).to_numpy()


# ---------------------------------------------------------------------------------------------
# Step 3: the Random Forest = many decision trees, each trained on a random part of the data,
# that vote. The share of trees voting "fire" is the model's fire probability.
# ---------------------------------------------------------------------------------------------
def train_random_forest(train: pd.DataFrame, features: list[str]) -> RandomForestClassifier:
    model = RandomForestClassifier(
        n_estimators=300,  # number of trees
        min_samples_leaf=50,  # every final decision is based on at least 50 square-weeks (less overfitting)
        max_features="sqrt",  # each split looks at a random few features, so trees differ
        max_samples=0.25,  # each tree sees a random 25% of rows: faster, and trees differ more
        n_jobs=-1,  # use all CPU cores
        random_state=SEED,  # same result every run
    )
    model.fit(train[features], train[TARGET])
    return model


# ---------------------------------------------------------------------------------------------
# Step 4: a fair comparison. AGRITEX/EMA can only follow up a limited number of alerts, so every
# method gets the SAME number of alerts: the number "same as last week" raises. Each method sends
# its alerts to its highest-risk square-weeks; then we count what happened.
# ---------------------------------------------------------------------------------------------
def top_n_alerts(scores: np.ndarray, n_alerts: int) -> np.ndarray:
    """True for the n_alerts highest scores. Ties are broken randomly (seeded) so no method gains from order."""
    tie_breaker = np.random.default_rng(SEED).random(len(scores)) * 1e-9
    order = np.argsort(-(scores + tie_breaker))
    alerts = np.zeros(len(scores), dtype=bool)
    alerts[order[:n_alerts]] = True
    return alerts


def evaluate(name: str, scores: np.ndarray, alerts: np.ndarray, rows: pd.DataFrame) -> dict:
    had_fire = rows[TARGET].to_numpy() == 1
    detections = rows["fires_next_7d"].to_numpy()
    caught = alerts & had_fire
    return {
        "method": name,
        "alerts": int(alerts.sum()),
        "fire_weeks_total": int(had_fire.sum()),
        "fire_weeks_caught": int(caught.sum()),
        "fire_weeks_missed": int((had_fire & ~alerts).sum()),
        "false_alarms": int((alerts & ~had_fire).sum()),
        "caught_%": 100 * caught.sum() / had_fire.sum(),
        "alerts_correct_%": 100 * caught.sum() / alerts.sum(),
        "detections_caught_%": 100 * detections[alerts].sum() / detections.sum(),
        "ranking_score_AP": average_precision_score(had_fire, scores),
    }


# ---------------------------------------------------------------------------------------------
# Step 5: first fires. A "first fire" = a fire in a square that had NO fire in the last 28 days.
# These are the hardest to predict (nothing is burning there yet) and the most useful to warn about.
# Two views:
#   a) of the alerts above, how many land on first fires?
#   b) a separate "first-fire watch list": each method picks its WATCH_LIST_SIZE riskiest quiet
#      square-weeks; how many really had a fire?
# ---------------------------------------------------------------------------------------------
def evaluate_first_fires(name: str, scores: np.ndarray, alerts: np.ndarray, rows: pd.DataFrame) -> dict:
    quiet = rows[QUIET_DAYS_COLUMN].to_numpy() == 0
    had_fire = rows[TARGET].to_numpy() == 1
    first_fire = quiet & had_fire
    watch = np.zeros(len(rows), dtype=bool)
    watch[np.flatnonzero(quiet)[top_n_alerts(scores[quiet], WATCH_LIST_SIZE)]] = True
    return {
        "method": name,
        "first_fires_total": int(first_fire.sum()),
        "first_fires_caught_by_alerts": int((alerts & first_fire).sum()),
        "watch_list_size": int(watch.sum()),
        "watch_list_fires_caught": int((watch & had_fire).sum()),
        "watch_list_false_alarms": int((watch & ~had_fire).sum()),
        "watch_list_correct_%": 100 * (watch & had_fire).sum() / watch.sum(),
        "ranking_score_AP_quiet": average_precision_score(had_fire[quiet], scores[quiet]),
    }


def explain(result: dict) -> None:
    r = result
    print(f"\n{r['method']}")
    print(f"  Raised {r['alerts']:,} alerts (square-weeks).")
    print(f"  Caught {r['fire_weeks_caught']:,} of {r['fire_weeks_total']:,} square-weeks that had a fire "
          f"({r['caught_%']:.0f}%), missed {r['fire_weeks_missed']:,}.")
    print(f"  False alarms: {r['false_alarms']:,}. So {r['alerts_correct_%']:.0f}% of alerts were followed by a real fire.")
    print(f"  Alerted squares contained {r['detections_caught_%']:.0f}% of all satellite fire detections.")


def main() -> None:
    start = time.time()

    print("Step 1: loading train (2016-2021) and validate (2022-2023). Test years are not loaded.")
    train, validate = load_data()
    print(f"  train: {len(train):,} rows   validate: {len(validate):,} rows")
    print(f"  validate square-weeks with a fire: {validate[TARGET].mean():.1%}")

    print("\nStep 2: baselines (no learning, just simple rules)")
    scores = {
        "Same as past years": baseline_past_years(validate),
        "Same as last week": baseline_last_week(validate),
    }

    print("\nStep 3: training two Random Forests on 2016-2021 (same settings, different features)...")
    models = {}
    for name, features in FORESTS.items():
        t0 = time.time()
        models[name] = train_random_forest(train, features)
        print(f"  {name}: {len(features)} features, {models[name].n_estimators} trees in {time.time() - t0:.0f} s")
        scores[name] = models[name].predict_proba(validate[features])[:, 1]

    print("\nStep 4: comparing on 2022-2023 with the same number of alerts for every method")
    n_alerts = int(scores["Same as last week"].sum())
    results = [evaluate(name, s, top_n_alerts(s, n_alerts), validate) for name, s in scores.items()]
    for result in results:
        explain(result)

    report = pd.DataFrame(results).set_index("method")
    print("\nSummary table:")
    print(report.round(3).to_string())

    print(f"\nStep 5: first fires (fire in a square with no fire in the last 28 days)")
    first = [evaluate_first_fires(name, s, top_n_alerts(s, n_alerts), validate) for name, s in scores.items()]
    first_report = pd.DataFrame(first).set_index("method")
    r = first[0]
    print(f"  2022-2023 had {r['first_fires_total']:,} first fires. Watch list = {WATCH_LIST_SIZE:,} quiet square-weeks per method.")
    print(first_report.round(3).to_string())

    kept_model, kept_features = models[KEEP_MODEL], FORESTS[KEEP_MODEL]
    importance = pd.Series(kept_model.feature_importances_, index=kept_features).sort_values(ascending=False)
    print(f"\nWhat the kept forest ({KEEP_MODEL}) relied on most (share of total importance):")
    print((100 * importance.head(10)).round(1).astype(str).add("%").to_string())

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(REPORT_FILE)
    first_report.to_csv(FIRST_FIRES_FILE)
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    # The probability cut-offs that produced the validated results above. The weekly forecast uses
    # them, so its "high risk" and "first-fire watch" lists mean exactly what this report measured.
    kept_scores = scores[KEEP_MODEL]
    quiet = validate[QUIET_DAYS_COLUMN].to_numpy() == 0
    alert_cutoff = float(np.sort(kept_scores)[::-1][n_alerts - 1])
    watch_cutoff = float(np.sort(kept_scores[quiet])[::-1][WATCH_LIST_SIZE - 1])
    print(f"\nCut-offs for weekly lists: high risk >= {alert_cutoff:.3f}, first-fire watch >= {watch_cutoff:.3f}")

    # Save the feature list and cut-offs WITH the model, so the forecast uses the right columns and lists
    bundle = {
        "name": KEEP_MODEL,
        "features": kept_features,
        "model": kept_model,
        "alert_cutoff": alert_cutoff,
        "watch_cutoff": watch_cutoff,
        "quiet_column": QUIET_DAYS_COLUMN,
        "validated": {
            "high_risk_correct_%": report.loc[KEEP_MODEL, "alerts_correct_%"],
            "high_risk_caught_%": report.loc[KEEP_MODEL, "caught_%"],
            "watch_correct_%": first_report.loc[KEEP_MODEL, "watch_list_correct_%"],
        },
    }
    joblib.dump(bundle, MODEL_FILE, compress=3)
    print(f"\nSaved {REPORT_FILE.relative_to(PROJECT_DIR)} and {MODEL_FILE.relative_to(PROJECT_DIR)} "
          f"[{KEEP_MODEL}] ({MODEL_FILE.stat().st_size / 1e6:.0f} MB). Total time {time.time() - start:.0f} s.")


if __name__ == "__main__":
    main()
