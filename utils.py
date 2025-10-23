# utils.py
import os, json, joblib, sqlite3, hashlib
from pathlib import Path

BASE = Path(__file__).parent
DB_PATH = BASE / "database" / "smarthealth.db"
MODEL_DIR = BASE / "model"

def get_conn():
    os.makedirs(DB_PATH.parent, exist_ok=True)
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def hash_password(password: str, salt: str = "smarthealth_salt"):
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()

def load_model():
    model_file = MODEL_DIR / "model.joblib"
    meta_file = MODEL_DIR / "meta.json"
    if model_file.exists() and meta_file.exists():
        data = joblib.load(model_file)
        meta = json.load(open(meta_file))
        return data["model"], data["scaler"], meta
    return None, None, None

DISEASE_TO_SPECIALTY = {
    "heart": "Cardiologist",
    "cardiac": "Cardiologist",
    "diabetes": "Endocrinologist",
    "stroke": "Neurologist",
    "thyroid": "Endocrinologist",
    "hypertension": "General Physician",
    "fever": "General Physician",
}

def suggest_specialty(disease: str):
    if not disease: return "General Physician"
    d = disease.lower()
    for k,v in DISEASE_TO_SPECIALTY.items():
        if k in d:
            return v
    return "General Physician"
