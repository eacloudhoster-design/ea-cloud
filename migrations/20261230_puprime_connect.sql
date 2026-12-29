-- Apply before enabling PU Prime in the app. No account data changes.
BEGIN;
SET LOCAL lock_timeout = '5s';
ALTER TABLE mt5_provisioning_requests
  DROP CONSTRAINT mt5_provisioning_requests_broker_check,
  ADD CONSTRAINT mt5_provisioning_requests_broker_check
    CHECK (broker IN ('deriv','exness','justmarkets','xm','rcg','puprime'));
ALTER TABLE mt5_account_inventory
  DROP CONSTRAINT mt5_account_inventory_broker_check,
  ADD CONSTRAINT mt5_account_inventory_broker_check
    CHECK (broker IN ('deriv','exness','justmarkets','xm','rcg','puprime'));
COMMIT;
