-- ============================================================
-- PostgreSQL 14+  –  Task 1: Transactions
-- ============================================================

CREATE SCHEMA IF NOT EXISTS bank;

DO $$ BEGIN
    CREATE TYPE bank.membership_tier AS ENUM ('free', 'premium');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE bank.transaction_category AS ENUM (
        'credit_card', 'debit_card', 'saving_card'
    );
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DROP TABLE IF EXISTS bank.transactions CASCADE;

CREATE TABLE bank.transactions (
    user_id              VARCHAR(10)                 NOT NULL,
    transaction_id       VARCHAR(10)                 NOT NULL,
    transaction_category bank.transaction_category   NOT NULL,
    created_at           TIMESTAMPTZ                 NOT NULL,
    membership           bank.membership_tier         NOT NULL,
    is_processed         BOOLEAN,
    is_successful        BOOLEAN,
    PRIMARY KEY (user_id, transaction_id),
    CONSTRAINT chk_success_requires_processing
        CHECK (is_successful IS NULL OR is_processed = TRUE OR is_successful = FALSE)
);

COMMENT ON TABLE  bank.transactions               IS 'All bank transactions. PK is (user_id, transaction_id).';
COMMENT ON COLUMN bank.transactions.is_processed  IS 'TRUE = processing attempted. NULL = pending.';
COMMENT ON COLUMN bank.transactions.is_successful IS 'TRUE = completed successfully. NULL = not yet processed.';

-- Query 1: filter - membership + year
CREATE INDEX idx_txn_membership_created     ON bank.transactions (membership, created_at);
-- Query 2: streak detection – only successful transactions
CREATE INDEX idx_txn_user_created_successful ON bank.transactions (user_id, created_at) WHERE is_successful = TRUE;
CREATE INDEX idx_txn_user_id               ON bank.transactions (user_id);

-- ───────────────────────── SNAPSHOT/assignment DATA ─────────────────────────
INSERT INTO bank.transactions
    (user_id, transaction_id, transaction_category, created_at, membership, is_processed, is_successful)
VALUES
    ('fd612', 'e291e', 'credit_card', '2022-01-25 17:55:45+00', 'premium', TRUE,  TRUE),
    ('bs502', 'r471v', 'debit_card',  '2022-07-11 12:43:45+00', 'free',    FALSE, NULL),
    ('ro100', 't095c', 'saving_card', '2021-09-01 01:14:45+00', 'free',    TRUE,  TRUE),
    ('ne592', 'p351b', 'credit_card', '2022-05-05 17:55:45+00', 'premium', TRUE,  FALSE),
    ('pw771', 'k238l', 'credit_card', '2022-12-15 07:10:59+00', 'premium', FALSE, NULL),
    ('ce230', 'y108d', 'credit_card', '2021-05-09 15:05:43+00', 'free',    FALSE, NULL),
    ('to389', 'h320k', 'debit_card',  '2023-01-05 03:11:03+00', 'premium', TRUE,  TRUE),
    ('to389', 'm159d', 'debit_card',  '2022-04-16 19:34:39+00', 'premium', TRUE,  FALSE);

-- ───────────────────────── TEST DATA – Query 1 (free users, 2022) ───────────────────
-- bs502(3) = snapshot + test + test
-- ce230(1) = test
-- zz999(1) = test 
INSERT INTO bank.transactions
    (user_id, transaction_id, transaction_category, created_at, membership, is_processed, is_successful)
VALUES
    ('bs502', 'x001a', 'credit_card', '2022-03-10 10:00:00+00', 'free', TRUE, TRUE),
    ('bs502', 'x002b', 'debit_card',  '2022-08-20 14:00:00+00', 'free', TRUE, TRUE),
    ('ce230', 'x003c', 'credit_card', '2022-11-01 09:00:00+00', 'free', TRUE, TRUE),
    ('ce230', 'x004d', 'saving_card', '2021-06-15 11:00:00+00', 'free', TRUE, TRUE), -- 2021 not 2022
    ('zz999', 'x005e', 'debit_card',  '2022-02-28 08:00:00+00', 'free', TRUE, TRUE);

-- ───────────────────────── TEST DATA – Query 2 (streak detection) ───────────────────
-- NOTE: All streak users use 'premium' so they don't pollute Query 1 results.
-- Expected: streak1, streak3
INSERT INTO bank.transactions
    (user_id, transaction_id, transaction_category, created_at, membership, is_processed, is_successful)
VALUES
    -- streak1: 4 consecutive credit_card → QUALIFIES
    ('streak1', 's001', 'credit_card', '2022-01-01 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak1', 's002', 'credit_card', '2022-01-02 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak1', 's003', 'credit_card', '2022-01-03 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak1', 's004', 'credit_card', '2022-01-04 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak1', 's005', 'debit_card',  '2022-01-05 10:00:00+00', 'premium', TRUE, TRUE),

    -- streak2: only 3 → DOES NOT QUALIFY
    ('streak2', 's006', 'credit_card', '2022-01-01 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak2', 's007', 'credit_card', '2022-01-02 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak2', 's008', 'credit_card', '2022-01-03 10:00:00+00', 'premium', TRUE, TRUE),

    -- streak3: break at s011, then 4 in a row → QUALIFIES
    ('streak3', 's009', 'debit_card', '2022-01-01 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak3', 's010', 'debit_card', '2022-01-02 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak3', 's011', 'debit_card', '2022-01-03 10:00:00+00', 'premium', TRUE, FALSE),
    ('streak3', 's012', 'debit_card', '2022-01-04 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak3', 's013', 'debit_card', '2022-01-05 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak3', 's014', 'debit_card', '2022-01-06 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak3', 's015', 'debit_card', '2022-01-07 10:00:00+00', 'premium', TRUE, TRUE),

    -- streak4: saving_card broken by credit_card → DOES NOT QUALIFY
    ('streak4', 's016', 'saving_card', '2022-02-01 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak4', 's017', 'saving_card', '2022-02-02 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak4', 's018', 'credit_card', '2022-02-03 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak4', 's019', 'saving_card', '2022-02-04 10:00:00+00', 'premium', TRUE, TRUE),
    ('streak4', 's020', 'saving_card', '2022-02-05 10:00:00+00', 'premium', TRUE, TRUE);