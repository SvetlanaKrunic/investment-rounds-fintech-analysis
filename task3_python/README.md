# Task 3: Python

## Folder Structure

```
task3_python/
├── calculate.py     ← business logic: streaming read, FX conversion, calculation
├── app.py           ← FastAPI REST API (bonus); imports calculate.py
├── requirements.txt
└── notes.md         ← design decisions
```

`app.py` imports `calculate_series_a()` from `calculate.py` instead of duplicating logic.
Separation of concerns: `calculate.py` has no knowledge of HTTP,
`app.py` contains no business logic.

---

## Running

### CLI

```bash
cd task3_python
python calculate.py --data ../data/python_task_data.csv
```

### API (bonus)

```bash
pip install -r requirements.txt
uvicorn app:app --reload --port 8001
```

- Swagger UI: http://localhost:8001/docs
- `GET /series-a/total` – total amount in USD
- `GET /series-a/stats` – total, average, count
- `GET /health`

CSV path is configurable via environment variable:
```bash
DATA_PATH=/path/to/file.csv uvicorn app:app --reload
```

---

## Results

```
Count   : 582 transactions (581 USD + 1 CAD converted)*
Total   : ~$4,380,458,300 USD*
Average : ~$7,539,515 USD*
```

*Exact value depends on frankfurter.app historical rate for 2007-11-01.