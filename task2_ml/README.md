# Task 2 – ML Model

## Folder Structure

```
task2_ml/
├── preprocessing.py    ← feature engineering + ColumnTransformer (shared by train and predict)
├── train.py            ← end-to-end training: load → split → SMOTE → XGBoost → HPO → save
├── predict.py          ← inference: CLI (single/batch) and functions imported by app.py
├── app.py              ← FastAPI REST API (bonus)
├── notebook.ipynb      ← EDA + post-training visualization
├── Dockerfile          ← Docker image (bonus)
├── docker-compose.yml  ← Docker Compose (bonus)
├── .dockerignore
├── requirements.txt
└── model/              ← created by train.py, git-ignored except .gitkeep
    └── .gitkeep        ← keeps the empty folder in Git
```

`preprocessing.py` is a separate module imported by both `train.py` and `predict.py`.

All transformations are in one place to eliminate training-serving skew.

`model/` folder is git-ignored because `.pkl` files can be hundreds of MB.
Potentially uploadable to HuggingFace Hub (permission from VegaIT team required).

---

## Running

### 1. Install dependencies

```bash
cd task2_ml
pip install -r requirements.txt
```

### 2. Train the model

```bash
# With HPO:
python train.py --data ../data/python_task_data.csv

# Without HPO:
python train.py --data ../data/python_task_data.csv --no-tune
```

Output: `model/model.pkl`, `model/label_encoder.pkl`, `model/model_meta.json`

### 4. Run the API (bonus)

```bash
uvicorn app:app --reload --port 8000
```

- Swagger UI: http://localhost:8000/docs
- `POST /predict` – prediction for a single input
- `GET /model/info` – model metrics and metadata
- `GET /health` – liveness check

### 5. Docker (bonus)

Model must be trained locally before building!

```bash
docker compose up --build -d
curl http://localhost:8000/health
```

### 6. HuggingFace upload (optional)

```bash
pip install huggingface_hub
huggingface-cli login
python train.py --data ../data/python_task_data.csv --upload --hf-repo username/investment-rounds-classifier
```