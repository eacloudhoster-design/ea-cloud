import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { isSupportedMt5Broker, reviewBrokers } from "../../lib/mt5-ui/supported-brokers.mjs";

test("PU Prime supports connection and manual review", () => {
  assert.ok(isSupportedMt5Broker("puprime"));
  assert.equal(reviewBrokers.filter(b => b.id === "puprime").length, 1);
  assert.equal(isSupportedMt5Broker("unknown"), false);
});

test("broker migration preserves existing rows and rejects unknown brokers", {skip: !process.env.PGLITE_MODULE}, async () => {
  const { PGlite } = await import(process.env.PGLITE_MODULE);
  const db = new PGlite();
  const tables = ["mt5_provisioning_requests", "mt5_account_inventory"];
  try {
    for (const table of tables) {
      await db.exec(`CREATE TABLE ${table} (broker text NOT NULL CHECK (broker IN ('deriv','exness','justmarkets','xm','rcg')));
        INSERT INTO ${table} VALUES ('rcg');`);
    }
    const sql = readFileSync("migrations/20261230_puprime_connect.sql", "utf8");
    await db.exec(sql);
    await db.exec(sql);
    for (const table of tables) {
      await db.exec(`INSERT INTO ${table} VALUES ('puprime')`);
      await assert.rejects(db.exec(`INSERT INTO ${table} VALUES ('unknown')`), {code:"23514"});
      assert.equal((await db.query(`SELECT count(*)::int AS n FROM ${table}`)).rows[0].n, 2);
    }
  } finally {
    await db.close();
  }
});
