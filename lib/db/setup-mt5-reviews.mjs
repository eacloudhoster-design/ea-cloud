// Explicit one-time maintenance command. Never run on an API request.
import pg from "pg";
import { readFile } from "node:fs/promises";

const url = new URL(
  "../../migrations/20261229_manual_mt5_review.sql",
  import.meta.url,
);
const client = new pg.Client({
  connectionString: process.env.DATABASE_URL,
  connectionTimeoutMillis: 10000,
  lock_timeout: 5000,
  statement_timeout: 30000,
});
try {
  if (!process.env.DATABASE_URL) throw new Error();
  const migration = await readFile(url, "utf8");
  await client.connect();
  await client.query(
    "SELECT id, email, first_name, last_name FROM app_access LIMIT 0",
  );
  await client.query(migration);
  await client.query(
    await readFile(
      new URL("20261231_manual_mt5_confirmation.sql", url),
      "utf8",
    ),
  );
  await client.query(`SELECT r.id, r.broker, r.login, r.server, r.submitted_at,
    r.verified_at, r.verified_by, r.approved_at, r.failed_at, r.approved_by, r.failed_by
    FROM manual_mt5_reviews r JOIN app_access a ON a.id=r.client_id LIMIT 0`);
  console.log("MT5 review table ready.");
} catch (error) {
  console.error(
    "MT5 review setup failed. Check DATABASE_URL and database permissions.",
    /^[0-9A-Z]{5}$/.test(error?.code ?? "") ? error.code : "",
  );
  process.exitCode = 1;
} finally {
  await client.end();
}
