import os
import glob
import time
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier

BASE_REQUIRED_COLS = ["N", "P", "temperature", "humidity", "ph", "rainfall", "label"]

def find_dataset():
    csv_files = glob.glob("data/*.csv")
    assert len(csv_files) > 0, "No se encontró ningún archivo CSV en data/"
    return csv_files[0]

def test_data_schema_and_quality():
    """Prueba de integridad y validación de esquema del dataset agroclimático."""
    df = pd.read_csv(find_dataset())
    
    # Verificar columnas base requeridas
    missing = [c for c in BASE_REQUIRED_COLS if c not in df.columns]
    assert not missing, f"Columnas faltantes en dataset: {missing}. Columnas actuales: {list(df.columns)}"
    
    # Verificar ausencia de nulos y tamaño mínimo
    assert df[BASE_REQUIRED_COLS].isnull().sum().sum() == 0, "El dataset contiene valores nulos"
    assert len(df) >= 100, "Dataset demasiado pequeño para entrenamiento productivo"
    
    # Validación de rangos agronómicos reales
    assert df["ph"].between(0, 14).all(), "Valores de pH fuera de rango físico (0-14)"
    assert df["humidity"].between(0, 100).all(), "Humedad relativa fuera de rango (0-100%)"
    assert (df["rainfall"] >= 0).all(), "Precipitación negativa detectada"

def test_model_inference_and_latency():
    """Prueba de contrato de inferencia y cumplimiento de SLO de latencia (< 200 ms)."""
    df = pd.read_csv(find_dataset())
    feature_cols = [c for c in df.columns if c != "label" and pd.api.types.is_numeric_dtype(df[c])]
    
    X = df[feature_cols]
    y = df["label"]
    
    clf = RandomForestClassifier(n_estimators=50, random_state=42)
    clf.fit(X, y)
    
    sample = X.iloc[[0]].to_numpy()
    start = time.perf_counter()
    prediction = clf.predict(sample)
    latency_ms = (time.perf_counter() - start) * 1000
    
    assert prediction is not None and len(prediction) == 1, "La predicción devolvió un formato inválido"
    assert latency_ms < 200.0, f"Violación de SLO: latencia de inferencia {latency_ms:.2f} ms > 200 ms"
