BEGIN;
CREATE TABLE IF NOT EXISTS manual_mt5_reviews (
 id uuid PRIMARY KEY,
 client_id integer NOT NULL,
 broker text NOT NULL,
 login text NOT NULL,
 server text NOT NULL,
 submitted_at timestamptz NOT NULL DEFAULT now(),
 approved_by integer,
 approved_at timestamptz,
 failed_by integer,
 failed_at timestamptz,
 CHECK ((approved_at IS NULL) = (approved_by IS NULL)),
 CHECK ((failed_at IS NULL) = (failed_by IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS manual_mt5_one_open
 ON manual_mt5_reviews(client_id,broker,login,lower(server)) WHERE failed_at IS NULL;
CREATE INDEX IF NOT EXISTS manual_mt5_history ON manual_mt5_reviews(client_id,submitted_at DESC);
COMMIT;
