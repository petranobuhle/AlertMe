"""Train a Random Forest fire-risk model and compare it with two simple baselines.

Data use (fixed in src/build_weekly_table.py):
    train    2016-2021 : the model learns from these years
    validate 2022-2023 : we compare methods on these years (the model has never seen them)
    test     2024-2025 : NOT loaded here. Kept locked for the final go/no-go test.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\train_model.py

Makes: models/random_forest.joblib, reports/validation_2022_2023.csv
"""

import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score

from build_weekly_table import OUT_FILE as TABLE_FILE
from clean_fires import PROJECT_DIR
from features import FEATURE_COLUMNS

TARGET = "fire_next_7d"
MODEL_FILE = PROJECT_DIR / "models" / "random_forest.joblib"
REPORT_FILE = PROJECT_DIR / "reports" / "validation_2022_2023.csv"
SEED = 42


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
def train_random_forest(train: pd.DataFrame) -> RandomForestClassifier:
    model = RandomForestClassifier(
        n_estimators=300,  # number of trees
        min_samples_leaf=50,  # every final decision is based on at least 50 square-weeks (less overfitting)
        max_features="sqrt",  # each split looks at a random few features, so trees differ
        max_samples=0.25,  # each tree sees a random 25% of rows: faster, and trees differ more
        n_jobs=-1,  # use all CPU cores
        random_state=SEED,  # same result every run
    )
    model.fit(train[FEATURE_COLUMNS], train[TARGET])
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

    print("\nStep 3: training the Random Forest on 2016-2021...")
    t0 = time.time()
    model = train_random_forest(train)
    print(f"  trained {model.n_estimators} trees in {time.time() - t0:.0f} s")
    scores["Random Forest"] = model.predict_proba(validate[FEATURE_COLUMNS])[:, 1]

    print("\nStep 4: comparing on 2022-2023 with the same number of alerts for every method")
    n_alerts = int(scores["Same as last week"].sum())
    results = [evaluate(name, s, top_n_alerts(s, n_alerts), validate) for name, s in scores.items()]
    for result in results:
        explain(result)

    report = pd.DataFrame(results).set_index("method")
    print("\nSummary table:")
    print(report.round(3).to_string())

    importance = pd.Series(model.feature_importances_, index=FEATURE_COLUMNS).sort_values(ascending=False)
    print("\nWhat the Random Forest relied on most (share of total importance):")
    print((100 * importance.head(10)).round(1).astype(str).add("%").to_string())

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(REPORT_FILE)
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_FILE, compress=3)
    print(f"\nSaved {REPORT_FILE.relative_to(PROJECT_DIR)} and {MODEL_FILE.relative_to(PROJECT_DIR)} "
          f"({MODEL_FILE.stat().st_size / 1e6:.0f} MB). Total time {time.time() - start:.0f} s.")


if __name__ == "__main__":
    main()
