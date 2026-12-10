-- Rate-limit private evidence checks without changing the public request age.
ALTER TABLE mt5_provisioning_requests
  ADD COLUMN IF NOT EXISTS reconciliation_checked_at timestamptz;
