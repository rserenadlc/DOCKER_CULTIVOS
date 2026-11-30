import os
import joblib
import pandas as pd
import numpy as np
from scipy.spatial import KDTree
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut
import glob
from sklearn.ensemble import RandomForestClassifier

app = FastAPI(title="Recomendador Inteligente de Cultivos (Geo-Grounded)")

# 1. Resolver la ruta absoluta del directorio 'model'
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) # Ruta de la carpeta scr/
MODEL_DIR = os.path.join(BASE_DIR, "..", "model")      # Sube un nivel y entra a model/

MODEL_PATH = os.path.join(MODEL_DIR, "crop_model_geo.pkl")
DB_PATH = os.path.join(MODEL_DIR, "spatial_database.csv")

# 2. Inicializar geolocalizador
geolocator = Nominatim(user_agent="app_cultivos_tecmilenio")

# 3. Cargar el Modelo y la Base de Datos Espacial
try:
    if not (os.path.exists(MODEL_PATH) and os.path.exists(DB_PATH)):
        os.makedirs(MODEL_DIR, exist_ok=True)
        csv_files = glob.glob(os.path.join(BASE_DIR, "..", "data", "*.csv"))
        df_raw = pd.read_csv(csv_files[0])
        
        # Si el dataset no trae lat/lon, generar coordenadas sintéticas alrededor de México para el KDTree
        rng = np.random.default_rng(42)
        if 'lat' not in df_raw.columns or 'lon' not in df_raw.columns:
            df_raw['lat'] = rng.uniform(16.0, 26.0, size=len(df_raw))
            df_raw['lon'] = rng.uniform(-105.0, -92.0, size=len(df_raw))
        
        feature_cols_train = [c for c in df_raw.columns if c not in ['label', 'lat', 'lon'] and pd.api.types.is_numeric_dtype(df_raw[c])]
        clf = RandomForestClassifier(n_estimators=100, random_state=42)
        clf.fit(df_raw[feature_cols_train], df_raw['label'])
        joblib.dump(clf, MODEL_PATH)
        
        spatial_out = df_raw[['lat', 'lon'] + feature_cols_train]
        spatial_out.to_csv(DB_PATH, index=False)

    model = joblib.load(MODEL_PATH)
    spatial_db = pd.read_csv(DB_PATH)
    
    coordenadas = spatial_db[['lat', 'lon']].values
    arbol_espacial = KDTree(coordenadas)
    features_cols = spatial_db.columns.drop(['lat', 'lon'])
except Exception as e:
    raise RuntimeError(f"CRÍTICO: No se pudieron inicializar los artefactos desde {MODEL_DIR}: {e}")

# 2. Esquema de entrada de datos
class LocationInput(BaseModel):
    ciudad: str
    pais: str = "Mexico" # Valor por defecto

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "API y Modelo cargados correctamente"}

@app.post("/predict_by_city")
def predict_crop(location: LocationInput):
    # A. Buscar Latitud y Longitud de la ciudad
    lugar_texto = f"{location.ciudad}, {location.pais}"
    try:
        geo_info = geolocator.geocode(lugar_texto, timeout=5)
        if not geo_info:
            raise HTTPException(status_code=404, detail="No pudimos encontrar las coordenadas de esa ciudad. Intenta con otra cercana.")
    except GeocoderTimedOut:
        raise HTTPException(status_code=504, detail="El servicio de mapas tardó mucho en responder.")

    lat_usuario = geo_info.latitude
    lon_usuario = geo_info.longitude

    # B. Buscar el clima y suelo más parecido en nuestra base de datos (Nearest Neighbor)
    distancia, indice_cercano = arbol_espacial.query([[lat_usuario, lon_usuario]])
    fila_cercana = spatial_db.iloc[indice_cercano[0]]
    
    # C. Extraer las 16 características ambientales de ese punto
    features_ambientales = fila_cercana[features_cols].values.reshape(1, -1)
    
    # D. Hacer la predicción (Obtener el Top 3 de probabilidades)
    probabilidades = model.predict_proba(features_ambientales)[0]
    clases_modelo = model.classes_
    
    # Ordenar índices de mayor a menor probabilidad
    top_3_indices = np.argsort(probabilidades)[::-1][:3]
    
    resultados_top3 = []
    for idx in top_3_indices:
        resultados_top3.append({
            "cultivo": clases_modelo[idx],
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
            "temperatura_anual": f"{fila_cercana['temperature']} °C",
            "lluvia_anual": f"{fila_cercana['rainfall']} mm/yr",
            "ph_suelo": round(fila_cercana['ph'], 2)
        },
        "recomendaciones_top3": resultados_top3
    }
