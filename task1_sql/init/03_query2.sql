-- ============================================================
-- Task 1, Query 2 (PostgreSQL)
-- Users with at least one streak of 4+ consecutive successful
-- transactions of the same transaction_category.
--
-- Technique: "Gaps and Islands" using dual ROW_NUMBER()
--
-- Core insight:
--   rn_overall         = row rank per user across ALL categories (by time)
--   rn_within_category = row rank per user+category (by time)
--   difference         = constant within a consecutive same-category run
--   when category changes → difference changes → new "island" (new streak)
-- ============================================================

WITH

successful_txns AS (
    SELECT
        user_id,
        transaction_category,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY user_id, transaction_category
            ORDER BY created_at
        ) AS rn_within_category,
        ROW_NUMBER() OVER (
            PARTITION BY user_id
            ORDER BY created_at
        ) AS rn_overall
    FROM bank.transactions
    WHERE is_successful = TRUE
),

island_groups AS (
    SELECT
        user_id,
        transaction_category,
        (rn_overall - rn_within_category) AS island_id
    FROM successful_txns
),

streak_sizes AS (
    SELECT
        user_id,
        transaction_category,
        island_id,
        COUNT(*) AS streak_length
    FROM island_groups
    GROUP BY user_id, transaction_category, island_id
)

SELECT DISTINCT user_id
FROM streak_sizes
WHERE streak_length >= 4
ORDER BY user_id;

-- Expected results (from test data):
--   streak1 → 4 consecutive credit_card (s001-s004)
--   streak3 → 4 consecutive debit_card (s012-s015, after break at s011)
--
-- NOT returned:
--   streak2 → only 3 credit_card
--   streak4 → saving_card broken by credit_card, no run of 4