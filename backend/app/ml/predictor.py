
import joblib
from pathlib import Path

from app.ml.preprocess import clean_text


# Locate the backend directory automatically
BACKEND_DIR = Path(__file__).resolve().parents[2]

# Actual location of trained model files
MODEL_DIR = BACKEND_DIR / "ml" / "model_artifacts"

MODEL_PATH = MODEL_DIR / "fake_job_model.pkl"
VECTORIZER_PATH = MODEL_DIR / "tfidf_vectorizer.pkl"


def load_model():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Model file not found: {MODEL_PATH}")

    if not VECTORIZER_PATH.is_file():
        raise FileNotFoundError(
            f"Vectorizer file not found: {VECTORIZER_PATH}"
        )

    model = joblib.load(MODEL_PATH)
    vectorizer = joblib.load(VECTORIZER_PATH)

    return model, vectorizer


def predict_job(description: str):
    model, vectorizer = load_model()

    cleaned_description = clean_text(description)
    processed_text = vectorizer.transform([cleaned_description])

    prediction = model.predict(processed_text)[0]

    probabilities = model.predict_proba(processed_text)[0]
    confidence = float(max(probabilities))

    return {
        "prediction": str(prediction),
        "confidence_score": round(confidence * 100, 2)
    }
