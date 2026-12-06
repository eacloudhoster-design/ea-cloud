-- Add audit events for proved zero-allocation outcomes; no account/licence changes.
BEGIN;
ALTER TABLE mt5_provisioning_audit DROP CONSTRAINT mt5_provisioning_audit_event_check;
ALTER TABLE mt5_provisioning_audit ADD CONSTRAINT mt5_provisioning_audit_event_check CHECK (event IN ('queued','provisioning','awaiting_verification','connected','review_required','cancelled','expired','capacity_deferred_no_allocation','failed_before_allocation','no_allocation_confirmed_retry_allowed'));
COMMIT;
