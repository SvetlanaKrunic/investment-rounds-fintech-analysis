# Task 1: SQL Notes

## SQL flavor: PostgreSQL 16

---

## Schema design

```sql
CREATE TABLE bank.transactions (
    user_id              VARCHAR(10)                 NOT NULL,  -- max 10
    transaction_id       VARCHAR(10)                 NOT NULL,  -- max 10
    transaction_category bank.transaction_category   NOT NULL,
    created_at           TIMESTAMPTZ                 NOT NULL,  -- saves timezone – fintech systems
    membership           bank.membership_tier        NOT NULL,  -- DB enforces valid values, no typos
    is_processed         BOOLEAN,                               -- `BOOLEAN` | true/false, 1 byte, native NULL
    is_successful        BOOLEAN,                               -- `BOOLEAN` | true/false, 1 byte, native NULL
    PRIMARY KEY (user_id, transaction_id),
    CONSTRAINT chk_success_requires_processing
        CHECK (is_successful IS NULL OR is_processed = TRUE OR is_successful = FALSE)
);
```

---

## Query 1 - notes

Date range filter instead of `EXTRACT(YEAR)`:
```sql

EXTRACT(YEAR FROM created_at) = 2022


created_at >= '2022-01-01' AND created_at < '2023-01-01'
```

---

## Query 2: Gaps and Islands - notes

Streak detection without a procedural loop, using pure SQL.

**Technique:**

Dual `ROW_NUMBER()` – industry-standard pattern for detecting consecutive sequences in SQL.

**Logic:**
```
rn_overall         = row rank per user_id (all categories, ordered by time)
rn_within_category = row rank per (user_id, category) (ordered by time)
difference         = constant within a consecutive run of the same category
                   = changes when the category changes → new "island"
```

Example for user `streak1`:
```
tx    | category    | rn_cat | rn_all | rn_all - rn_cat
s001  | credit_card | 1      | 1      | 0  ← same streak
s002  | credit_card | 2      | 2      | 0  ← same streak
s003  | credit_card | 3      | 3      | 0  ← same streak
s004  | credit_card | 4      | 4      | 0  ← same streak (length=4, qualifies)
s005  | debit_card  | 1      | 5      | 4  ← new streak
```

**Assumptions:**
1. Transaction order is determined by `created_at`
2. An unsuccessful transaction (`is_successful = FALSE`) breaks the streak
3. Two identical `created_at` values for the same user – order is undefined;
   PostgreSQL is consistent within a single query but not deterministic

**Complexity:**
O(n log n)

due to sorting within window functions.

---

## Test data - created

Each streak user tests exactly one *edge* case:

| User | Scenario | Result |
|------|----------|--------|
| streak1 | 4 consecutive credit_card |   Qualifies |
| streak2 | Only 3 consecutive |   Does not qualify |
| streak3 | Break, then 4 in a row |   Qualifies |
| streak4 | Streak broken by different category |   Does not qualify |

All streak users have `membership = 'premium'` so they do not
contaminate Query 1 results (which filters for `'free'` only).