# Task 1 – SQL (SQL flavor: PostgreSQL 16)

## Folder Structure

```
task1_sql/
├── docker-compose.yml     ← starts the PostgreSQL container
├── init/                  ← Docker loads these automatically on first run
│   ├── 01_schema.sql      ← creates schema, types, table, indexes, inserts data
│   ├── 02_query1.sql      ← Query 1: transaction count per free user in 2022
│   └── 03_query2.sql      ← Query 2: users with a streak of 4+ successful transactions
└── notes.md               ← design decisions
```

Files are in `init/` because the Docker PostgreSQL image automatically executes all
`.sql` files from `/docker-entrypoint-initdb.d/` on first startup, which means no manual data loading is required.

---

## Running – Docker (recommended)

```bash
cd task1_sql
docker compose up -d
```

```bash
docker exec -it investment_rounds_db psql -U postgres -d investment_rounds -c "SELECT COUNT(*) FROM bank.transactions;"

```

Query1 and Query2:

```bash
docker exec -i investment_rounds_db psql -U postgres -d investment_rounds < init/02_query1.sql
docker exec -i investment_rounds_db psql -U postgres -d investment_rounds < init/03_query2.sql
```

Reset (fresh start):

```bash
docker compose down -v && docker compose up -d
```

---

## Running – Local PostgreSQL

```bash
createdb -U postgres investment_rounds
psql -U postgres -d investment_rounds -f task1_sql/init/01_schema.sql
psql -U postgres -d investment_rounds -f task1_sql/init/02_query1.sql
psql -U postgres -d investment_rounds -f task1_sql/init/03_query2.sql
```

---

## Expected Results

**Query 1:**
```
 user_id | transaction_count
---------+-------------------
 bs502   |                 3
 ce230   |                 1
 zz999   |                 1
```

**Query 2:**
```
 user_id
---------
 streak1
 streak3
```