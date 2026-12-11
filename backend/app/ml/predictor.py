import joblib
from pathlib import Path
from app.core.config import settings
from app.ml.preprocess import clean_text


MODEL_DIR = Path(settings.MODEL_ARTIFACTS_DIR)

MODEL_PATH = MODEL_DIR / "fake_job_model.pkl"
VECTORIZER_PATH = MODEL_DIR / "tfidf_vectorizer.pkl"


def load_model():
    if not MODEL_PATH.exists() or not VECTORIZER_PATH.exists():
        raise FileNotFoundError(
            "ML model files not found. Train the model first."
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