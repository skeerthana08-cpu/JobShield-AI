# AI-Based Fake Job/Internship Detection System

A 5th-semester CSE mini project: a full-stack ML-powered web app that detects fraudulent job and internship postings using NLP and machine learning.

---

## Dataset

**Real / Fake Job Posting Prediction** by Shivam Bansal  
- Source: [Kaggle](https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction)  
- Original: University of the Aegean — EMSCAD Project (http://emscad.samos.aegean.gr/)  
- License: **CC0 Public Domain** — no restrictions on use or redistribution  
- Size: ~18,000 job postings (~800 fraudulent)

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React.js (Vite), Vanilla CSS |
| Backend | Python 3.14, FastAPI, Uvicorn |
| Database | MySQL + SQLAlchemy 2.x |
| ML | Scikit-learn, TF-IDF, Logistic Regression, Random Forest |
| Auth | PyJWT + passlib[bcrypt] |
| Config | python-dotenv |

---

## Setup

### Prerequisites
- Python 3.14+
- Node.js 18+
- MySQL Community Server 8+

### 1 — Clone and Configure

```bash
git clone <repo-url>
cd AI-faked-job-detection
```

Copy the environment template and fill in your values:

```bash
copy backend\.env.example backend\.env
```

Then open `backend\.env` and set:
- `DATABASE_URL` — your MySQL connection string
- `JWT_SECRET_KEY` — generate one with: `python -c "import secrets; print(secrets.token_hex(32))"`
- `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` — your desired admin credentials

### 2 — Create MySQL Database

Connect to MySQL and run:

```sql
CREATE DATABASE fake_job_detection CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 3 — Download the Dataset

**Option A — Kaggle CLI (automated):**
```bash
python -m pip install kaggle
# Place kaggle.json at C:\Users\<you>\.kaggle\kaggle.json
kaggle datasets download -d shivamb/real-or-fake-fake-jobposting-prediction -p backend/ml/data --unzip
```

**Option B — Manual download:**
1. Visit https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction
2. Click **Download** (requires free Kaggle account)
3. Extract `fake_job_postings.csv` into `backend/ml/data/`

### 4 — Install Backend Dependencies

```bash
cd backend
python -m pip install -r requirements.txt
```

### 5 — Run Database Migrations

```bash
cd backend
python -c "from database import Base, engine; Base.metadata.create_all(bind=engine)"
```

### 6 — Seed Admin Account (One-Time)

```bash
cd backend
python seed_admin.py
```

This reads `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` from `.env`, hashes the password with bcrypt, and creates the admin user. It is safe to run multiple times — it skips creation if the email already exists.

### 7 — Train the ML Model (One-Time)

```bash
cd backend
python ml/train_model.py
```

Outputs model accuracy metrics and saves `.pkl` artifacts to `ml/model_artifacts/`.

### 8 — Start the Backend

```bash
cd backend
uvicorn main:app --reload --port 8000
```

API docs available at: http://localhost:8000/docs

### 9 — Install and Start Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend available at: http://localhost:5173

---

## Project Structure

```
AI-faked-job-detection/
├── backend/
│   ├── .env.example         # Template — copy to .env and fill values
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── auth.py
│   ├── seed_admin.py        # One-time admin account creation
│   ├── requirements.txt
│   ├── routers/
│   │   ├── auth_router.py
│   │   ├── jobs_router.py
│   │   ├── reports_router.py
│   │   └── admin_router.py
│   └── ml/
│       ├── DATASET_INFO.md
│       ├── train_model.py
│       ├── predict.py
│       ├── feature_engineering.py
│       ├── data/            # Place fake_job_postings.csv here (gitignored)
│       └── model_artifacts/ # Generated .pkl files (gitignored)
├── frontend/
│   └── src/
│       ├── pages/
│       └── components/
├── .gitignore
└── README.md
```

---

## Security Notes

- Passwords hashed with bcrypt (cost factor 12)
- JWT tokens expire in 24 hours
- All credentials stored in `.env` (never committed)
- CORS restricted to localhost in development
- Admin endpoints require `role=admin` in JWT claims
