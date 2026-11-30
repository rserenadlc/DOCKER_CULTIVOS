import os
import glob
import hashlib
import json
import joblib
import mlflow
import mlflow.sklearn
import pandas as pd
from datetime import datetime, timezone
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score

ACCURACY_THRESHOLD = 0.90

def compute_file_hash(filepath: str) -> str:
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            sha256.update(chunk)
    return sha256.hexdigest()[:12]

def main():
    csv_path = glob.glob("data/*.csv")[0]
    data_hash = compute_file_hash(csv_path)
    df = pd.read_csv(csv_path)

    feature_cols = [c for c in df.columns if c != "label" and pd.api.types.is_numeric_dtype(df[c])]
    X = df[feature_cols]
    y = df["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("cultivos-agroclimatico-prod")

    version_tag = os.getenv("GITHUB_RUN_NUMBER", "local-1")

    with mlflow.start_run(run_name=f"build-v1.0.{version_tag}") as run:
        params = {"n_estimators": 100, "random_state": 42, "max_depth": 12}
        clf = RandomForestClassifier(**params)
        clf.fit(X_train, y_train)

        preds = clf.predict(X_test)
        acc = accuracy_score(y_test, preds)
        f1 = f1_score(y_test, preds, average="weighted")

        mlflow.log_params(params)
        mlflow.log_param("features", ",".join(feature_cols))
        mlflow.log_param("dataset_path", csv_path)
        mlflow.log_param("dataset_sha256", data_hash)
        mlflow.log_metric("accuracy", acc)
        mlflow.log_metric("f1_weighted", f1)
        mlflow.sklearn.log_model(
            clf,
            name="model",
            skops_trusted_types=["sklearn.tree._tree.Tree"]
        )

        if acc < ACCURACY_THRESHOLD:
            raise RuntimeError(
                f"Quality Gate fallido: accuracy={acc:.4f} < umbral={ACCURACY_THRESHOLD}"
            )

        os.makedirs("mlops/artifacts", exist_ok=True)
        joblib.dump(clf, "mlops/artifacts/model_prod.joblib")

        metadata = {
            "model_version": f"v1.0.{version_tag}",
            "mlflow_run_id": run.info.run_id,
            "features_used": feature_cols,
            "dataset_sha256": data_hash,
            "accuracy": round(acc, 4),
            "f1_weighted": round(f1, 4),
            "status": "APPROVED_FOR_PRODUCTION",
            "timestamp_utc": datetime.now(timezone.utc).isoformat()
        }
        with open("mlops/artifacts/model_manifest.json", "w") as f:
            json.dump(metadata, f, indent=2)

        print(f"[MLOps] Modelo aprobado: {json.dumps(metadata)}")

if __name__ == "__main__":
    main()
