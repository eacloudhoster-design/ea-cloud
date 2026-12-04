-- New direct-order intent journal; never broadcasts through trade_signals.
BEGIN;
ALTER TABLE ea_bot_commands ADD COLUMN IF NOT EXISTS owner_credential_hash text CHECK(owner_credential_hash ~ '^[a-f0-9]{64}$');
ALTER TABLE ea_bot_commands ADD COLUMN IF NOT EXISTS consent_started_at timestamptz;
CREATE TABLE IF NOT EXISTS scanner_execution_requests (
 id uuid PRIMARY KEY,
 owner_id integer NOT NULL REFERENCES app_access(id),
 scan_id uuid NOT NULL REFERENCES scanner_reports(id),
 session_hash text NOT NULL CHECK(session_hash ~ '^[a-f0-9]{64}$'),
 owner_credential_hash text NOT NULL CHECK(owner_credential_hash ~ '^[a-f0-9]{64}$'),
 login text NOT NULL,
 server text NOT NULL,
 lot_size numeric(18,8) NOT NULL CHECK(lot_size>0),
 positions integer NOT NULL CHECK(positions>0),
 state text NOT NULL CHECK(state IN ('queued','preparing','executing','complete','blocked','uncertain','expired')),
 receipt jsonb,
 error_code text,
 aliases jsonb NOT NULL DEFAULT '[]'::jsonb,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 expires_at timestamptz NOT NULL DEFAULT clock_timestamp()+interval '10 minutes',
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(owner_id,scan_id)
);
CREATE INDEX IF NOT EXISTS scanner_execution_pending ON scanner_execution_requests(created_at) WHERE state IN ('queued','preparing','executing');
COMMIT;
