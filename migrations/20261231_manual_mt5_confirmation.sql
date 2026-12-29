BEGIN;
SET LOCAL lock_timeout = '5s';
ALTER TABLE manual_mt5_reviews
  ADD COLUMN IF NOT EXISTS verified_by integer,
  ADD COLUMN IF NOT EXISTS verified_at timestamptz;
COMMIT;
