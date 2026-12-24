BEGIN;
ALTER TABLE app_access ADD COLUMN IF NOT EXISTS app_access_enabled boolean NOT NULL DEFAULT true;

-- Keep historical identifiers even if an account is later removed.
CREATE TABLE IF NOT EXISTS app_access_audit (
  id serial PRIMARY KEY,
  actor_id integer NOT NULL,
  client_id integer NOT NULL,
  previous_enabled boolean NOT NULL,
  enabled boolean NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
COMMIT;
