# train_model.py
import os, json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

BASE = Path(__file__).parent
MODEL_DIR = BASE / "model"
CSV_PATH = BASE / "data" / "Training.csv"

def find_target(df):
    for c in ["prognosis","target","label","disease","diagnosis"]:
        if c in df.columns:
            return c
    # fallback: assume last column is target
    return df.columns[-1]

def train(csv_path=CSV_PATH, model_dir=MODEL_DIR):
    if not csv_path.exists():
        raise FileNotFoundError(f"Training CSV not found: {csv_path}")
    df = pd.read_csv(csv_path)
    target = find_target(df)
    X = df.drop(columns=[target]).select_dtypes(include=[int,float]).fillna(0)
    if X.shape[1] == 0:
        raise ValueError("Training CSV has no numeric features. Convert features to numeric.")
    y = df[target].astype(str)
    scaler = StandardScaler().fit(X)
    Xs = scaler.transform(X)
    X_train, X_test, y_train, y_test = train_test_split(Xs, y, test_size=0.2, random_state=42)
    clf = RandomForestClassifier(n_estimators=100, random_state=42)
    clf.fit(X_train, y_train)
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": clf, "scaler": scaler}, model_dir / "model.joblib")
    with open(model_dir / "meta.json","w",encoding="utf-8") as f:
        json.dump({"features": list(X.columns), "score": float(clf.score(X_test, y_test))}, f)
    print("Model trained and saved to", model_dir)

if __name__ == "__main__":
    train()
