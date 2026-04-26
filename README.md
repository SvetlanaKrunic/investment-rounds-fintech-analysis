# Investment Rounds – Interview Assignment

> A series of assignments designed to showcase technical knowledge across SQL, machine learning (ML), and Python — mirroring real challenges in a data engineering / data science role.

---

## Project Structure

```
SvetlanaKrunic_InvestmentRounds/
├── data/
│   └── python_task_data.csv     ← shared dataset for Tasks 2 & 3
├── task1_sql/                   ← Task 1: SQL
├── task2_ml/                    ← Task 2: ML Classification Model
├── task3_python/                ← Task 3: Python (streaming + API)
├── .gitignore
└── README.md
```

---

## Task 1: SQL

> The following table is a snapshot of a table in a bank's data warehouse which stores data for each transaction processed by the bank (the original table has millions of rows). Each row has a unique combination of `user_id` / `transaction_id`, which together serve as the table's primary key.


**Dataset snapshot:**

| user_id | transaction_id | transaction_category | created_at | membership | is_processed | is_successful |
|---------|---------------|---------------------|------------|------------|-------------|--------------|
| fd612 | e291e | credit_card | 2022-01-25 17:55:45 | premium | yes | yes |
| bs502 | r471v | debit_card | 2022-07-11 12:43:45 | free | no | NULL |
| ro100 | t095c | saving_card | 2021-09-01 01:14:45 | free | yes | yes |
| ne592 | p351b | credit_card | 2022-05-05 17:55:45 | premium | yes | no |
| pw771 | k238l | credit_card | 2022-12-15 07:10:59 | premium | no | NULL |
| ce230 | y108d | credit_card | 2021-05-09 15:05:43 | free | no | NULL |
| to389 | h320k | debit_card | 2023-01-05 03:11:03 | premium | yes | yes |
| to389 | m159d | debit_card | 2022-04-16 19:34:39 | premium | yes | no |

**Assignment:**
Using any SQL flavor (please specify which):

1. Write a query that counts the number of transactions per user that took place in 2022 and were made by a user with a `free` membership.
2. Write a query that lists all users that had at least one streak of 4 transactions. transactions. A streak
is defined as having 4 or more **successful consecutive transactions** of the same `transaction_category`.

**Solution:** PostgreSQL 16 with industry-standard schema design — `ENUM` types instead of `VARCHAR`, `BOOLEAN` instead of `'yes'/'no'` strings, `TIMESTAMPTZ` for financial timestamps, named schema separation, and partial indexes. Query 2 uses the **Gaps and Islands** window function pattern.

```bash
cd task1_sql
docker compose up -d
docker exec -i investment_rounds_db psql -U postgres -d investment_rounds < init/02_query1.sql
docker exec -i investment_rounds_db psql -U postgres -d investment_rounds < init/03_query2.sql
```

→ [`task1_sql/README.md`](task1_sql/README.md) · [`task1_sql/notes.md`](task1_sql/notes.md)

---

## Task 2: ML Model

> Using `python_task_data.csv`, create a classification model that predicts which type of funding round a company is receiving (`angel`, `seed`, `a`, `b`, `c`) based on other available features. **Bonus:** expose the model via an API endpoint and dockerize the application.

**Solution:** XGBoost multi-class classifier (9 classes) with SMOTE oversampling inside an `ImbPipeline` to prevent data leakage, `RandomizedSearchCV` with `StratifiedKFold` for hyperparameter tuning, and a centralized `preprocessing.py` module shared by training and inference to eliminate training-serving skew. Served via FastAPI with automatic Swagger documentation.

```bash
cd task2_ml
pip install -r requirements.txt

python train.py --data ../data/python_task_data.csv

uvicorn app:app --reload --port 8000
# → http://localhost:8000/docs
```

→ [`task2_ml/README.md`](task2_ml/README.md) · [`task2_ml/notes.md`](task2_ml/notes.md)

---

## Task 3: Python

> Analyze `python_task_data.csv` and calculate the **total and average amounts** of all Series A funding rounds. The dataset contains 1,460 rows but a real dataset may exceed 100,000 rows — **develop the solution with minimal RAM usage**. **Bonus:** expose the result via an API endpoint.

**Solution:** O(1) memory streaming via `csv.DictReader` — only one row is held in memory at any time regardless of file size. Non-USD amounts (1 CAD row in Series A) are converted to USD using the **historical exchange rate for the exact funded date** via [frankfurter.app](https://api.frankfurter.app) which is the fintech industry standard for historical FX conversion. Results are cached with `@lru_cache` at both the API and FX rate level.

```bash
cd task3_python
python calculate.py --data ../data/python_task_data.csv

uvicorn app:app --reload --port 8001
# → http://localhost:8001/docs
```

→ [`task3_python/README.md`](task3_python/README.md) · [`task3_python/notes.md`](task3_python/notes.md)

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| SQL | PostgreSQL 16, Docker |
| ML | XGBoost, scikit-learn, imbalanced-learn |
| API | FastAPI, Uvicorn, Pydantic v2 |
| Data | pandas, NumPy |
| FX rates | frankfurter.app (open-source, no API key) |
| Versioning | Git, HuggingFace Hub (model artifacts) |
