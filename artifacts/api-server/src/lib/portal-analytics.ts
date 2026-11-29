export const analyticsPeriods = {
  "24H": { hours: 24, bucket: "hour" },
  "7D": { hours: 168, bucket: "day" },
  "30D": { hours: 720, bucket: "day" },
  "90D": { hours: 2160, bucket: "week" },
  ALL: { hours: null, bucket: "month" },
} as const;

export function analyticsPeriod(value: unknown) {
  return typeof value === "string" && Object.hasOwn(analyticsPeriods, value)
    ? analyticsPeriods[value as keyof typeof analyticsPeriods] : undefined;
}

// $1 is the authenticated mentor ID; only the superadmin route can pass NULL.
// Use the common clock for every bucket and return only grouped data or safe event fields.
export const portalAnalyticsQuery = `
WITH
clients_in_scope AS (
  SELECT created_at FROM clients WHERE ($1::integer IS NULL OR mentor_id = $1)
),
mentors_in_scope AS (
  SELECT status, created_at FROM users WHERE $1::integer IS NULL AND role = 'mentor'
),
app_in_scope AS (
  SELECT id, status FROM app_access WHERE ($1::integer IS NULL OR mentor_id = $1)
),
settings AS (
  SELECT s.mt5_connected, s.copying_enabled, s.mt5_login, s.mt5_server, s.mt5_broker
  FROM client_settings s JOIN app_in_scope a ON a.id = s.client_id
  WHERE a.status = 'approved'
),
licences AS (
  SELECT CASE WHEN status = 'active' AND expires_at <= now() THEN 'expired' ELSE status END AS status
  FROM licenses WHERE ($1::integer IS NULL OR mentor_id = $1)
),
trades AS (
  SELECT created_at, status, signal_kind, volume
  FROM trade_executions WHERE ($1::integer IS NULL OR mentor_id = $1)
  AND ($2::integer IS NULL OR created_at >= now() - make_interval(hours => $2))
),
registrations AS (
  SELECT created_at, 1 AS clients, 0 AS mentors FROM clients_in_scope
  UNION ALL
  SELECT created_at, 0, 1 FROM mentors_in_scope
),
growth AS (
  SELECT date_trunc($3::text, created_at AT TIME ZONE 'UTC') AS bucket,
    sum(clients)::int AS clients, sum(mentors)::int AS mentors
  FROM registrations WHERE ($2::integer IS NULL OR created_at >= now() - make_interval(hours => $2))
  GROUP BY 1
),
execution_series AS (
  SELECT date_trunc($3::text, created_at AT TIME ZONE 'UTC') AS bucket,
    count(*) FILTER (WHERE status = 'success')::int AS successful,
    count(*) FILTER (WHERE status = 'failed')::int AS failed
  FROM trades WHERE status IN ('success', 'failed') GROUP BY 1
),
bucket_limits AS (
  SELECT date_trunc($3::text, now() AT TIME ZONE 'UTC') AS ending,
    CASE WHEN $2::integer IS NULL THEN NULL
      ELSE date_trunc($3::text, (now() - make_interval(hours => $2)) AT TIME ZONE 'UTC') END AS starting,
    CASE $3::text WHEN 'hour' THEN interval '1 hour' WHEN 'day' THEN interval '1 day'
      WHEN 'week' THEN interval '1 week' ELSE interval '1 month' END AS step
),
growth_timeline AS (
  SELECT b.bucket, coalesce(g.clients, 0) AS clients, coalesce(g.mentors, 0) AS mentors
  FROM bucket_limits l CROSS JOIN LATERAL generate_series(
    CASE WHEN EXISTS (SELECT 1 FROM growth) THEN coalesce(l.starting, (SELECT min(bucket) FROM growth)) END,
    l.ending, l.step
  ) b(bucket) LEFT JOIN growth g ON g.bucket = b.bucket
),
execution_timeline AS (
  SELECT b.bucket, coalesce(t.successful, 0) AS successful, coalesce(t.failed, 0) AS failed
  FROM bucket_limits l CROSS JOIN LATERAL generate_series(
    CASE WHEN EXISTS (SELECT 1 FROM execution_series) THEN coalesce(l.starting, (SELECT min(bucket) FROM execution_series)) END,
    l.ending, l.step
  ) b(bucket) LEFT JOIN execution_series t ON t.bucket = b.bucket
),
recent_events AS (
  SELECT type, created_at AS at FROM activity
  WHERE ($1::integer IS NULL OR mentor_id = $1)
    AND ($2::integer IS NULL OR created_at >= now() - make_interval(hours => $2))
  UNION ALL
  SELECT 'mt5_connection', c.connected_at FROM client_mt5_connections c
  JOIN app_in_scope a ON a.id = c.client_id
  WHERE c.status = 'connected' AND ($2::integer IS NULL OR c.connected_at >= now() - make_interval(hours => $2))
  UNION ALL
  SELECT 'execution_' || status, created_at FROM trades WHERE status IN ('success', 'failed')
),
broker_counts AS (
  SELECT coalesce(nullif(trim(mt5_broker), ''), nullif(trim(mt5_server), ''), 'Unspecified') AS name, count(*)::int AS value
  FROM settings WHERE mt5_connected GROUP BY 1 ORDER BY value DESC, name LIMIT 10
),
heat AS (
  SELECT extract(isodow from created_at AT TIME ZONE 'UTC')::int AS day,
    extract(hour from created_at AT TIME ZONE 'UTC')::int AS hour, count(*)::int AS value
  FROM trades WHERE status IN ('success', 'failed') GROUP BY 1, 2
)
SELECT jsonb_build_object(
  'asOf', now(),
  'totals', jsonb_build_object(
    'clients', (SELECT count(*) FROM clients_in_scope),
    'newClients', (SELECT coalesce(sum(clients),0) FROM growth),
    'previousClients', (SELECT count(*) FROM clients_in_scope WHERE $2::integer IS NOT NULL
      AND created_at >= now() - make_interval(hours => $2 * 2)
      AND created_at < now() - make_interval(hours => $2)),
    'mentors', (SELECT count(*) FROM mentors_in_scope),
    'approvedMentors', (SELECT count(*) FROM mentors_in_scope WHERE status = 'approved'),
    'pendingMentors', (SELECT count(*) FROM mentors_in_scope WHERE status = 'pending'),
    'rejectedMentors', (SELECT count(*) FROM mentors_in_scope WHERE status = 'rejected'),
    'pendingAppUsers', (SELECT count(*) FROM app_in_scope WHERE status = 'pending'),
    'appUsers', (SELECT count(*) FROM app_in_scope WHERE status = 'approved'),
    'licences', (SELECT count(*) FROM licences),
    'active', (SELECT count(*) FROM licences WHERE status = 'active'),
    'expired', (SELECT count(*) FROM licences WHERE status = 'expired'),
    'suspended', (SELECT count(*) FROM licences WHERE status IN ('inactive', 'suspended')),
    'otherLicences', (SELECT count(*) FROM licences WHERE status NOT IN ('active','expired','inactive','suspended')),
    'capacity', (SELECT license_limit FROM users WHERE id = $1),
    'connected', (SELECT count(*) FROM settings WHERE mt5_connected),
    'disconnected', (SELECT count(*) FROM settings WHERE NOT mt5_connected AND nullif(mt5_login, '') IS NOT NULL),
    'enabled', (SELECT count(*) FROM settings WHERE copying_enabled),
    'paused', (SELECT count(*) FROM settings WHERE NOT copying_enabled AND mt5_connected),
    'inactive', (SELECT count(*) FROM app_in_scope a WHERE a.status = 'approved') -
      (SELECT count(*) FROM settings WHERE copying_enabled OR mt5_connected),
    'successful', (SELECT count(*) FROM trades WHERE status = 'success'),
    'executed', (SELECT count(*) FROM trades WHERE status = 'success' AND signal_kind IN ('OPEN','CLOSE')),
    'failed', (SELECT count(*) FROM trades WHERE status = 'failed'),
    'lots', (SELECT sum(volume) FROM trades WHERE status = 'success' AND signal_kind = 'OPEN')
  ),
  'growth', coalesce((SELECT jsonb_agg(g ORDER BY g.bucket) FROM growth_timeline g), '[]'::jsonb),
  'trades', coalesce((SELECT jsonb_agg(t ORDER BY t.bucket) FROM execution_timeline t), '[]'::jsonb),
  'brokers', coalesce((SELECT jsonb_agg(b ORDER BY b.value DESC, b.name) FROM broker_counts b), '[]'::jsonb),
  'heatmap', coalesce((SELECT jsonb_agg(h) FROM heat h), '[]'::jsonb),
  'events', coalesce((SELECT jsonb_agg(e ORDER BY e.at DESC) FROM
    (SELECT type, at FROM recent_events ORDER BY at DESC LIMIT 12) e), '[]'::jsonb)
) AS analytics
`;
