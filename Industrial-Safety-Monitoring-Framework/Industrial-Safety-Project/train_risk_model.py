"""Train a demonstration classifier from fictional, rule-labelled scenarios.

This is NOT an industrial hazard prediction model. The synthetic rules below
are illustrative design assumptions, not occupational safety limits.
No live sensor records, database writes or MQTT commands are used.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split

SEED = 42
N_SCENARIOS = 3000
FEATURES = [
    "temperature",
    "humidity",
    "simulated_gas_event",
    "vibration_event",
    "helmet_violations",
]
LABELS = ["Low", "Medium", "High"]
OUTPUT_DIR = Path(__file__).resolve().parent / "risk_demo_artifacts"

# Arbitrary DEMONSTRATION rules; not scientifically established thresholds.
# The simulated gas event is a fictional scenario flag, not MQ-2 ADC or ppm.
DEMO_RULES = {
    "temperature_at_least_35_demo_points": 1,
    "humidity_at_least_80_demo_points": 1,
    "simulated_gas_event_points": 2,
    "vibration_event_points": 1,
    "any_helmet_violation_points": 2,
    "low_max_score": 1,
    "medium_max_score": 3,
}


def generate_scenarios(n=N_SCENARIOS, seed=SEED):
    rng = np.random.default_rng(seed)
    data = pd.DataFrame({
        "temperature": rng.uniform(20, 45, n).round(1),
        "humidity": rng.uniform(35, 95, n).round(1),
        "simulated_gas_event": rng.binomial(1, 0.25, n),
        "vibration_event": rng.binomial(1, 0.35, n),
        "helmet_violations": rng.choice(
            [0, 1, 2, 3], size=n, p=[0.65, 0.20, 0.10, 0.05]
        ),
    })
    score = (
        (data["temperature"] >= 35).astype(int)
        + (data["humidity"] >= 80).astype(int)
        + 2 * data["simulated_gas_event"]
        + data["vibration_event"]
        + 2 * (data["helmet_violations"] > 0).astype(int)
    )
    data["rule_score"] = score
    data["risk_label"] = np.select(
        [score <= 1, score <= 3],
        ["Low", "Medium"],
        default="High",
    )
    data["data_source"] = "synthetic_demo"
    return data


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    data = generate_scenarios()
    # Remove exact duplicate inputs before splitting.
    data = data.drop_duplicates(subset=FEATURES).reset_index(drop=True)
    X = data[FEATURES]
    y = data["risk_label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=SEED, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=150,
        max_depth=10,
        min_samples_leaf=2,
        random_state=SEED,
        class_weight="balanced",
    )
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)
    macro_f1 = f1_score(y_test, predictions, average="macro")
    report = classification_report(
        y_test, predictions, labels=LABELS, zero_division=0,
        output_dict=True,
    )
    matrix = confusion_matrix(y_test, predictions, labels=LABELS)

    data["split"] = "train"
    data.loc[X_test.index, "split"] = "test"
    data.to_csv(OUTPUT_DIR / "synthetic_risk_scenarios.csv", index=False)

    joblib.dump(
        {
            "model": model,
            "features": FEATURES,
            "labels": LABELS,
            "source": "synthetic_demo",
            "rules": DEMO_RULES,
        },
        OUTPUT_DIR / "risk_demo_model.joblib",
    )

    metrics = {
        "data_source": "synthetic_demo",
        "interpretation": "Agreement with fictional rules on held-out synthetic scenarios, not real-world predictive accuracy.",
        "seed": SEED,
        "scenario_count": len(data),
        "training_count": len(X_train),
        "test_count": len(X_test),
        "class_counts": {
            str(k): int(v) for k, v in y.value_counts().items()
        },
        "accuracy": float(accuracy),
        "macro_f1": float(macro_f1),
        "classification_report": report,
        "confusion_matrix_labels": LABELS,
        "confusion_matrix": matrix.tolist(),
        "demo_rules": DEMO_RULES,
    }
    (OUTPUT_DIR / "risk_demo_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_csv(
        OUTPUT_DIR / "risk_demo_confusion_matrix.csv",
        index_label="actual_rule_label"
    )

    print("\nSYNTHETIC DEMONSTRATION ONLY - not field validated")
    print(f"Scenarios: {len(data)}")
    print(f"Training: {len(X_train)} | Test: {len(X_test)}")
    print("\nClass distribution:")
    print(y.value_counts().reindex(LABELS).to_string())
    print("\nHeld-out synthetic rule agreement:")
    print(f"Accuracy: {accuracy:.2%}")
    print(f"Macro F1: {macro_f1:.4f}")
    print(classification_report(
        y_test, predictions, labels=LABELS, zero_division=0
    ))
    print("Confusion matrix (rows=rule labels, columns=predictions):")
    print(pd.DataFrame(matrix, index=LABELS, columns=LABELS))
    print("\nSaved artifacts:", OUTPUT_DIR)
    print("Training completed successfully!")


if __name__ == "__main__":
    main()
