-- ============================================================
-- Task 1, Query 1 (PostgreSQL)
-- Count transactions per user: year 2022, membership = 'free'
--
-- Note: date range filter (>= / <) is used instead of EXTRACT(YEAR)
-- because it allows the B-tree index on created_at to be used directly,
-- which is significantly faster on large tables.
-- ============================================================

SELECT
    user_id,
    COUNT(*) AS transaction_count
FROM bank.transactions
WHERE
    membership = 'free'
    AND created_at >= '2022-01-01 00:00:00+00'
    AND created_at <  '2023-01-01 00:00:00+00'
GROUP BY
    user_id
ORDER BY
    transaction_count DESC,
    user_id;

-- Expected results (from test data):
--   bs502 → 3  (r471v + x001a + x002b)
--   ce230 → 1  (x003c; x004d is 2021 so excluded)
--   zz999 → 1  (x005e)