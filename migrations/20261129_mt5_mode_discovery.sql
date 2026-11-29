-- Read-only broker discovery only; verified inventory/execution still require demo or live.
ALTER TABLE mt5_provisioning_requests DROP CONSTRAINT IF EXISTS mt5_provisioning_requests_account_mode_check;
ALTER TABLE mt5_provisioning_requests ADD CONSTRAINT mt5_provisioning_requests_account_mode_check CHECK(account_mode IN ('demo','live','auto'));
