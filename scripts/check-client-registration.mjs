// Run in the API environment. Read-only unless --apply is explicitly supplied.
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

export async function checkRegistration(client, apply = false) {
  // Verify session storage first. Never change the schema on a connection
  // missing the prerequisite tables, or read any account data.
  await client.query("SELECT token_hash, kind, account_id, credential_hash, expires_at, absolute_expires_at, last_seen_at FROM browser_sessions LIMIT 0");
  await client.query("SELECT id, first_name, last_name, email, password, plan, status, license_key, mentor_id, created_at, updated_at FROM app_access LIMIT 0");
  if (apply) {
    const sql = await readFile(new URL("../migrations/20261223_app_access_control.sql", import.meta.url), "utf8");
    if (!sql.startsWith("BEGIN;")) throw new Error("Transactional migration required");
    try {
      await client.query(sql.replace("BEGIN;", "BEGIN; SET LOCAL lock_timeout = '5s'; SET LOCAL statement_timeout = '30s';"));
    } catch (error) {
      await client.query("ROLLBACK").catch(() => {});
      throw error;
    }
  }
  await client.query("SELECT app_access_enabled FROM app_access LIMIT 0");
  await client.query("SELECT id, actor_id, client_id, previous_enabled, enabled, created_at FROM app_access_audit LIMIT 0");
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (!process.env.DATABASE_URL || process.argv.length > 3 || (process.argv[2] && process.argv[2] !== "--apply")) {
    console.error("Requires DATABASE_URL. Usage: node scripts/check-client-registration.mjs [--apply]");
    process.exitCode = 1;
  } else {
    const { Client } = createRequire(new URL("../lib/db/package.json", import.meta.url))("pg");
    const client = new Client({ connectionString: process.env.DATABASE_URL, connectionTimeoutMillis: 10000 });
    try {
      await client.connect();
      await checkRegistration(client, process.argv[2] === "--apply");
      console.log("Registration, browser session and app access columns are present.");
    } catch (error) {
      console.error("Registration schema check failed.", error.code || "Connection or migration error",
        error.code === "42703" || error.code === "42P01" ? "Check the session and app access migrations." : "");
      process.exitCode = 1;
    } finally {
      await client.end().catch(() => {});
    }
  }
}
