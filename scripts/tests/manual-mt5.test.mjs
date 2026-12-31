import { supportedMt5Brokers } from "../../lib/mt5-ui/supported-brokers.mjs";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { sessionFixture } from "./helpers/browser-session-fixture.mjs";

test(
  "manual review is audited, isolated and cannot activate trading",
  { skip: !process.env.PGLITE_MODULE },
  async (t) => {
    const { app, engine } = await sessionFixture();
    const server = app.listen(0, "127.0.0.1");
    await new Promise((resolve) => server.once("listening", resolve));
    t.after(async () => {
      await new Promise((resolve) => server.close(resolve));
      await engine.close();
    });
    const sql = readFileSync(
      "migrations/20261229_manual_mt5_review.sql",
      "utf8",
    );
    const call = (path, cookie = "", body, method = body ? "POST" : "GET") =>
      fetch("http://127.0.0.1:" + server.address().port + "/api/" + path, {
        method,
        headers: {
          cookie,
          origin: "https://eahost.co.za",
          "content-type": "application/json",
        },
        body: JSON.stringify(body),
      });
    const login = async (email, path = "auth/login") => {
      const res = await call(path, "", {
        email: email + "@example.invalid",
        password: "Test-only-pass-123!",
      });
      assert.equal(res.status, 200);
      return res.headers.get("set-cookie").split(";")[0];
    };
    const client = await login("client", "app/login"),
      admin = await login("superadmin2"),
      mentor = await login("mentor1");
    const path = "app/manual-mt5",
      portal = "superadmin/manual-mt5";
    for (const [route, cookie] of [
      [path, client],
      [portal, admin],
    ]) {
      const response = await call(route, cookie);
      assert.equal(response.status, 503);
      assert.equal((await response.json()).code, "MT5_REVIEW_SCHEMA_MISSING");
    }
    const form = { login: "12345", server: "PUPrime-Demo", broker: "puprime" };
    const connect = {
      ...form,
      password: "fixture-only",
      requestAssignment: true,
      reviewIfUnassigned: true,
    };
    const missing = await call("app/mt5-connect", client, connect);
    assert.equal(missing.status, 503);
    assert.equal((await missing.json()).code, "MT5_REVIEW_UNAVAILABLE");
    const confirmation = readFileSync(
      "migrations/20261231_manual_mt5_confirmation.sql",
      "utf8",
    );
    for (let attempt = 0; attempt < 2; attempt++) {
      await engine.exec(sql);
      await engine.exec(confirmation);
    }
    assert.deepEqual(await (await call(path, client)).json(), []);

    assert.equal((await call(path, "", form)).status, 401);
    assert.equal(
      (await call(path, client, { ...form, password: "test" })).status,
      400,
    );
    const submit = await call("app/mt5-connect", client, connect);
    assert.equal(submit.status, 202);
    const result = await submit.json();
    assert.equal(result.connected, false);
    assert.equal(result.executionEnabled, false);
    assert.ok(!JSON.stringify(result).includes("fixture-only"));
    const row = result.review;
    const repeat = await call("app/mt5-connect", client, connect);
    assert.equal((await repeat.json()).review.id, row.id);
    assert.equal(
      (await call("app/mt5-connect", client, { ...connect, login: "4321" }))
        .status,
      409,
    );
    assert.equal((await (await call(path, client)).json()).length, 1);
    assert.equal(row.status, "pending");
    assert.equal((await (await call(path, client, form)).json()).id, row.id);
    assert.equal((await call(portal, mentor)).status, 403);
    assert.equal(
      (await (await call(portal, admin)).json())[0].login,
      form.login,
    );
    const [detail] = await (await call(portal, admin)).json();
    assert.equal(detail.email, "client@example.invalid");
    assert.equal(detail.broker, form.broker);
    assert.equal(detail.server, form.server);
    assert.equal(typeof detail.first_name, "string");
    assert.equal(typeof detail.last_name, "string");
    assert.deepEqual(Object.keys(detail).sort(), [
      "broker",
      "email",
      "first_name",
      "id",
      "last_name",
      "login",
      "server",
      "status",
      "submitted_at",
    ]);
    const permit = (allow) =>
      call(path + "/" + row.id + "/launch-consent", client, { allow });
    const launch = (cookie) =>
      call(portal + "/" + row.id + "/launch", cookie, {});
    const redeem = (ticket) => call("terminal-launch/redeem", "", { ticket });
    assert.equal((await launch(admin)).status, 409);
    assert.equal((await permit(true)).status, 200);
    assert.equal((await launch(mentor)).status, 403);
    const first = (await (await launch(admin)).json()).ticket;
    await permit(false);
    assert.equal((await redeem(first)).status, 403);
    await permit(true);
    const token = (await (await launch(admin)).json()).ticket;
    assert.match(token, /^[a-f0-9]{64}$/);
    const responses = await Promise.all([redeem(token), redeem(token)]);
    assert.deepEqual(responses.map((r) => r.status).sort(), [200, 403]);
    assert.deepEqual(await responses.find((r) => r.ok).json(), form);
    assert.equal((await launch(admin)).status, 409);
    const decide = (cookie, decision, expected = "pending") =>
      call(portal + "/" + row.id, cookie, { decision, expected }, "PATCH");
    assert.equal((await decide(mentor, "failed")).status, 403);
    assert.equal((await decide(admin, "connected")).status, 400);
    assert.equal((await decide(admin, "provisional")).status, 200);
    assert.equal((await decide(admin, "failed")).status, 409);
    assert.equal(
      (await (await call(path, client)).json())[0].status,
      "provisional",
    );
    assert.equal((await decide(admin, "failed", "provisional")).status, 200);
    assert.equal((await (await call(path, client)).json())[0].status, "failed");
    const audit = await engine.query(
      "SELECT approved_by,failed_by FROM manual_mt5_reviews",
    );
    assert.deepEqual(audit.rows, [{ approved_by: 2, failed_by: 2 }]);
    assert.equal((await call(path, client, form)).status, 201);
    for (const { id: broker } of supportedMt5Brokers) {
      const body = { broker, login: "00999", server: broker + "-Demo 6" };
      const responses = await Promise.all([
        call(path, client, body),
        call(path, client, {
          ...body,
          login: "999",
          server: body.server.toLowerCase(),
        }),
      ]);
      const [record, other] = await Promise.all(responses.map((r) => r.json()));
      assert.ok(record.id);
      assert.equal(record.id, other.id);
      assert.equal(record.status, "pending");
      const details = (await (await call(portal, admin)).json()).filter(
        (r) => r.broker === broker && r.login === "999",
      );
      assert.equal(details.length, 1);
      assert.equal(details[0].id, record.id);
      assert.equal(details[0].server.toLowerCase(), body.server.toLowerCase());
      const verify = (cookie) =>
        call(
          portal + "/" + record.id,
          cookie,
          { decision: "verified", expected: "pending" },
          "PATCH",
        );
      assert.equal((await verify(mentor)).status, 403);
      assert.equal((await verify(admin)).status, 200);
      assert.equal((await verify(admin)).status, 409);
      const refreshed = (await (await call(path, client)).json()).find(
        (r) => r.id === record.id,
      );
      assert.equal(refreshed.status, "verified");
      assert.equal(refreshed.connected, undefined);
    }
    await engine.exec(
      "UPDATE app_access SET app_access_enabled=false WHERE id=10",
    );
    assert.equal((await call(path, client)).status, 403);
  },
);

import { terminalCheck } from "../../lib/mt5-ui/terminal-check.mjs";
test("terminal check binds the exact account and server without execution or credential access", () => {
  const source = terminalCheck("12345", "PUPrime-Demo");
  assert.match(source, /TERMINAL_CONNECTED/);
  assert.match(source, /ACCOUNT_LOGIN\) != 12345/);
  assert.match(source, /ACCOUNT_SERVER\) != "PUPrime-Demo"/);
  assert.doesNotMatch(
    source,
    /OrderSend|WebRequest|password|#import|FileOpen|Socket/i,
  );
  assert.equal(terminalCheck("12345", 'demo";\nOrderSend();'), null);
  assert.equal(terminalCheck("1;2", "demo"), null);
});
