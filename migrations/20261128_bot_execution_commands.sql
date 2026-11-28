-- Additive command journal; does not modify existing accounts, licences or policies.
BEGIN;
CREATE TABLE IF NOT EXISTS ea_bot_commands (
 sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 id uuid NOT NULL UNIQUE,
 owner_id integer NOT NULL REFERENCES app_access(id),
 action text NOT NULL CHECK(action IN ('start','stop')),
 session_hash text NOT NULL CHECK(session_hash ~ '^[a-f0-9]{64}$'),
 state text NOT NULL CHECK(state IN ('pending','claimed','active','stopped','superseded','blocked','held','expired')),
 error_code text,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(id,owner_id)
);
CREATE INDEX IF NOT EXISTS ea_bot_commands_pending ON ea_bot_commands(sequence) WHERE state IN ('pending','claimed');
CREATE TABLE IF NOT EXISTS ea_bot_runtime (
 owner_id integer PRIMARY KEY REFERENCES app_access(id),
 command_id uuid NOT NULL,
 desired boolean NOT NULL DEFAULT false,
 state text NOT NULL CHECK(state IN ('start_requested','starting','active','stop_requested','stopping','stopped','blocked','held','expired')),
 error_code text,
 aliases jsonb NOT NULL DEFAULT '[]'::jsonb,
 expires_at timestamptz,
 updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(command_id,owner_id) REFERENCES ea_bot_commands(id,owner_id)
);
COMMIT;
