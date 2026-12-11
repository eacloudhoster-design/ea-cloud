# Universal client enrollment recovery

Continue from PR212. The obsolete VPS compatibility-management launcher forcibly
set `MT5_PROVISIONING_CONSUMER=1` even though its unit disabled it. This December 2
bundle raced the current supervised consumer. It passed raw PostgreSQL client
rows (`mentor_id`, `license_key`) to the camel-case licence resolver, rejected a
valid licensed client before broker dispatch, then classified every exception as
uncertain and erased queued credentials. Six recent failed requests had no
allocator/private intent record. Existing authenticated no-allocation reconciliation
sealed those UUIDs before allowing fresh owner submissions. No history was replayed.

The compatibility launcher now always disables its embedded consumer. The sole
supervised enrollment consumer keeps one root-only serial Node/DB bridge alive,
restricts stream commands to enrollment maintenance and never sends orders.
Timeouts discard the bridge without replay. CPU admission now measures physical
idle headroom (steal and IO-wait remain unavailable), rather than rejecting solely
on lagging load average. At diagnosis load exceeded 4 on two CPUs while sampled
physical idle exceeded 50%. Actual CPU exhaustion still refuses allocation,
including before load average rises. Disk/first-boot growth and management-memory
reserves are unchanged. The driver rechecks resources under its allocation lock.

Capacity-deferred requests keep encrypted credentials, remain unclaimed, and
publish the existing client-facing capacity code using the existing audit schema.
Claim/success clear stale capacity errors. A successful connection wakes the
original-owner publisher; a first Start can wake it before claiming if its binding
has not yet appeared. This does not issue grants or clear holds. Unowned placeholder
standbys no longer consume resident processes; owned accounts are unaffected.

## Actual production evidence

A previously queued client Exness demo account ending **273**, server
`Exness-MT5Trial10`, automatically received a clean terminal. Actual SDK/broker proof
reported connected, nonsimulated, demo, balance/equity **14.86**, zero positions and
pending orders, read-only and execution disabled. Client59 is approved with an
active licence issued by mentor2 and a matching licence email. Its engine binding
is `owned_standby` under that original client. No Start consent was invented.

A separate owner-submitted live request ending440 remains encrypted and queued
because another terminal would breach physical disk/RAM reserves. No broker
execution or live authentication success is claimed for that request.

Original follower SDK PID173931 and shared copier PID107698 were unchanged by the
rollout. Existing broker trade/comment acceptance is preserved; no financial test
orders were submitted. The compatibility deployment initially exposed a copied
pnpm dependency-path problem; its node_modules now points to the original accepted
management release dependencies. Management startup is verified, with its embedded
consumer disabled.

Ten resource/bridge tests, 84 controller tests, 29 worker-creation tests, eight
ownership tests, five retained-reconnect tests and five focused Node tests cover
licence DTO normalization, exclusive management configuration, no-allocation retry,
uncertainty preservation, audit-schema-compatible capacity notices and identity
binding. API typecheck/build pass. These automated fixtures are not broker tests.

## Operational selectors and checks

- Compatibility management: `management-enrollment-single-consumer-20261211`.
- Provisioning bridge/driver: `enrollment-single-consumer-20261211`.
- Original-owner publisher: `owner-enrollment-resource-20261211`.
- Start controller: `universal-client-enrollment-20261211`.

```bash
sudo systemctl status ea-engine-management ea-private-provisioner \
  ea-provisioning-intent-consumer ea-engine-enrollment.timer \
  ea-bot-session-controller ea-bot-readiness-controller ea-copy-engine
sudo systemctl is-enabled ea-provisioning-intent-consumer.service
sudo journalctl -u ea-provisioning-intent-consumer --since '-10 min' --no-pager
sudo journalctl -u ea-engine-management --since '-10 min' --no-pager
df -h /
free -m
```

The persistent provisioning service is enabled at boot; its old trigger timer is
disabled. Never start another embedded queue consumer. No per-customer VPS command
is required: Connect in the existing application submits the original owner and
uses their licence, followed by normal authenticated Start.

Root-only rollback selector records and cleanup inventory are under
`/var/lib/ea-cloud/validation/ENROLLMENT_*_20261211.json`. They record exact unit
paths, prior driver selector and preserved SDK PIDs. Roll back only code/selectors;
never roll back allocator DBs, credentials, journals or customer/licence records.
A compatibility rollback must keep the embedded consumer disabled; restoring its
old forced-enabled launcher recreates the defect. Source-map cleanup removed only
unreferenced old build maps, preserving referenced/recent releases, code and backups.

Disk and RAM remain tight. Physical holds must remain until capacity is available;
there is no registered-user, subscription or account-count cap. Do not purchase
infrastructure or discard customer terminals to clear a hold.

## Fresh follower Start follow-up

The client's genuine subsequent Start exposed a separate fresh-profile defect:
Options initially opens on Server, and rapid Ctrl+Tab events did not select the
Expert Advisors page in the new Exness terminal. Both attempts failed closed
before SDK worker activation; neither was called Running. Existing account startup
had reused a previously selected Expert Advisors page and did not expose this.

The shared permission helper now waits for the exact bound terminal to receive
foreground focus, opens Options with paced key events, and selects real tab-control
pages using TCM_SETCURFOCUS until the expected Expert Advisors controls are present.
It does not hardcode a broker or tab index. Original path/login/process uniqueness,
signed owner grant, mode/tenant policy and unchanged DLL checks are preserved.
Both current controller release roots received this shared helper; no SDK/copier
restart occurred. Six navigation/readiness and two permission-authority tests pass.

Native verification deliberately selected Server tab0 before invoking the stopped
account's original-owner revoke operation. The helper found Expert Advisors,
confirmed algorithmic/Python trading disabled and DLL permissions unchanged, and
closed Options successfully. No financial order was sent. Evidence:
`ENROLLMENT_PERMISSIONS_FRESH_OPTIONS_20261211.json`. The earlier blocked requests
remain fenced: the client must submit a genuine fresh Start through the existing
application to verify execution activation. No approval or browser session was
fabricated to retry a blocked request.
