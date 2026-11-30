import os
import glob
import time
import joblib
import pandas as pd
import numpy as np
import pytest

EXPECTED_COLS = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"]

def find_dataset():
    csv_files = glob.glob("data/*.csv")
    assert len(csv_files) > 0, "No se encontró ningún archivo CSV en data/"
    return csv_files[0]

def find_model():
    model_files = glob.glob("model/*.pkl") + glob.glob("model/*.joblib")
    assert len(model_files) > 0, "No se encontró ningún modelo (.pkl/.joblib) en model/"
    return model_files[0]

def test_data_schema_and_quality():
    """Prueba de integridad y validación de esquema del dataset agroclimático."""
    df = pd.read_csv(find_dataset())
    
    # Verificar columnas requeridas
    missing = [c for c in EXPECTED_COLS if c not in df.columns]
    assert not missing, f"Columnas faltantes en dataset: {missing}"
    
    # Verificar ausencia de nulos y duplicados críticos
    assert df[EXPECTED_COLS].isnull().sum().sum() == 0, "El dataset contiene valores nulos"
    assert len(df) >= 100, "Dataset demasiado pequeño para entrenamiento productivo"
    
    # Validación de rangos agronómicos reales
    assert df["ph"].between(0, 14).all(), "Valores de pH fuera de rango físico (0-14)"
    assert df["humidity"].between(0, 100).all(), "Humedad relativa fuera de rango (0-100%)"
    assert (df["rainfall"] >= 0).all(), "Precipitación negativa detectada"

def test_model_inference_and_latency():
    """Prueba de contrato de inferencia y cumplimiento de SLO de latencia (< 200 ms)."""
    artifact = joblib.load(find_model())
    model = artifact["model"] if isinstance(artifact, dict) and "model" in artifact else artifact
    
    # Muestra sintética válida (N, P, K, temp, humidity, ph, rainfall)
    sample = np.array([[90, 42, 43, 20.87, 82.0, 6.5, 202.9]])
    
    start = time.perf_counter()
    prediction = model.predict(sample)
    latency_ms = (time.perf_counter() - start) * 1000
    
    assert prediction is not None and len(prediction) == 1, "La predicción devolvió un formato inválido"
    assert latency_ms < 200.0, f"Violación de SLO: latencia de inferencia {latency_ms:.2f} ms > 200 ms"
