import os
import joblib
import pandas as pd
import numpy as np
from scipy.spatial import KDTree
from sklearn.ensemble import RandomForestClassifier
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut

app = FastAPI(title="Recomendador Inteligente de Cultivos (Geo-Grounded)")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "..", "model")
DATA_DIR = os.path.join(BASE_DIR, "..", "data")

MODEL_PATH = os.path.join(MODEL_DIR, "crop_model_geo.pkl")
DB_PATH = os.path.join(MODEL_DIR, "spatial_database.csv")

GEO_CSV = os.path.join(DATA_DIR, "crop_recommendation_geo.csv")
LOC_CSV = os.path.join(DATA_DIR, "crop_locations.csv")

geolocator = Nominatim(user_agent="app_cultivos_tecmilenio")

FEATURE_COLS = [
    "N", "P", "exch_bases", "ph", "soc", "clay", "sand", "cec",
    "temperature", "temp_min_month", "temp_max_month", "humidity",
    "rainfall", "rain_seasonality", "solar_radiation", "elevation"
]

# Construir artefactos desde los 2 datasets reales (crop_recommendation_geo + crop_locations)
if not (os.path.exists(MODEL_PATH) and os.path.exists(DB_PATH)):
    os.makedirs(MODEL_DIR, exist_ok=True)
    df_geo = pd.read_csv(GEO_CSV)
    df_loc = pd.read_csv(LOC_CSV)

    # Unir ambos datasets por 'id' para vincular cada estación climática con su lat/lon real
    df_merged = pd.merge(df_geo, df_loc[["id", "lat", "lon"]], on="id", how="inner")

    clf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
    clf.fit(df_merged[FEATURE_COLS], df_merged["label"])
    joblib.dump(clf, MODEL_PATH)

    spatial_out = df_merged[["lat", "lon"] + FEATURE_COLS]
    spatial_out.to_csv(DB_PATH, index=False)

model = joblib.load(MODEL_PATH)
spatial_db = pd.read_csv(DB_PATH)

coordenadas = spatial_db[["lat", "lon"]].values
arbol_espacial = KDTree(coordenadas)
features_cols = spatial_db.columns.drop(["lat", "lon"])

class LocationInput(BaseModel):
    ciudad: str
    pais: str = "Mexico"

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "API y Modelo cargados correctamente"}

@app.post("/predict_by_city")
def predict_crop(location: LocationInput):
    lugar_texto = f"{location.ciudad}, {location.pais}"
    try:
        geo_info = geolocator.geocode(lugar_texto, timeout=5)
        if not geo_info:
            raise HTTPException(
                status_code=404,
                detail="No pudimos encontrar las coordenadas de esa ciudad. Intenta con otra cercana."
            )
    except GeocoderTimedOut:
        raise HTTPException(status_code=504, detail="El servicio de mapas tardó mucho en responder.")

    lat_usuario = geo_info.latitude
    lon_usuario = geo_info.longitude

    distancia, indice_cercano = arbol_espacial.query([[lat_usuario, lon_usuario]])
    fila_cercana = spatial_db.iloc[indice_cercano[0]]

    features_ambientales = fila_cercana[features_cols].values.reshape(1, -1)

    probabilidades = model.predict_proba(features_ambientales)[0]
    clases_modelo = model.classes_

    top_3_indices = np.argsort(probabilidades)[::-1][:3]

    resultados_top3 = []
    for idx in top_3_indices:
        resultados_top3.append({
            "cultivo": str(clases_modelo[idx]).capitalize(),
            "probabilidad": f"{probabilidades[idx] * 100:.1f}%"
        })

    return {
        "status": "success",
        "ubicacion_detectada": {
            "direccion": geo_info.address,
            "latitud": lat_usuario,
            "longitud": lon_usuario
        },
        "condiciones_estimadas": {
            "temperatura_anual": f"{round(float(fila_cercana['temperature']), 1)} °C",
            "lluvia_anual": f"{round(float(fila_cercana['rainfall']), 1)} mm/yr",
            "ph_suelo": round(float(fila_cercana["ph"]), 2)
        },
        "recomendaciones_top3": resultados_top3
    }
