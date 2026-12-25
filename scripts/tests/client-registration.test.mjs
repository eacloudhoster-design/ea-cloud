import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { sessionFixture } from "./helpers/browser-session-fixture.mjs";
import { checkRegistration } from "../check-client-registration.mjs";

test("client registration across the app access migration", { skip: !process.env.PGLITE_MODULE }, async () => {
  const { app, engine } = await sessionFixture();
  const server = app.listen(0, "127.0.0.1");
  await once(server, "listening");
  const client = { query: sql => engine.exec(sql) };
  const register = () => fetch(`http://127.0.0.1:${server.address().port}/api/app/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ firstName: "Test", lastName: "User", email: "signup@example.invalid", password: "Only-for-this-test", plan: "monthly" }),
  });
  try {
    // This database exists only in memory.
    await engine.exec("DROP TABLE app_access_audit; ALTER TABLE app_access DROP COLUMN app_access_enabled");
    await assert.rejects(checkRegistration(client), { code: "42703" });
    assert.equal((await register()).status, 500);
    await checkRegistration(client, true);
    await engine.exec("UPDATE app_access SET app_access_enabled=false WHERE id=10");
    await checkRegistration(client, true);
    await checkRegistration(client);
    const response = await register();
    assert.equal(response.status, 201);
    assert.match(response.headers.get("set-cookie"), /HttpOnly/);
    assert.equal((await response.json()).client.status, "pending");
    assert.equal((await register()).status, 409);
    assert.deepEqual((await engine.query("SELECT status,app_access_enabled FROM app_access WHERE id=10")).rows,
      [{status:"approved",app_access_enabled:false}]);
  } finally {
    server.close();
    await engine.close();
  }
});
