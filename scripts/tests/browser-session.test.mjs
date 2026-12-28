import { test } from "node:test";
import assert from "node:assert/strict";
import { sessionFixture } from "./helpers/browser-session-fixture.mjs";

test(
  "persistent cookie sessions, revocation, expiry, renewal and role isolation",
  {
    timeout: 30000,
    skip:
      !process.env.PGLITE_MODULE &&
      "Set PGLITE_MODULE for disposable PostgreSQL tests",
  },
  async () => {
    const { app, engine, api } = await sessionFixture();
    const server = app.listen(0, "127.0.0.1");
    await new Promise((r) => server.once("listening", r));
    const wss = api.createWsServer(server);
    const { default: WebSocket } =
      await import("../../artifacts/api-server/node_modules/ws/wrapper.mjs");
    const call = (path, options = {}) =>
      fetch(`http://127.0.0.1:${server.address().port}` + path, options);
    const login = async (email, client = false) => {
      const response = await call(
        client ? "/api/app/login" : "/api/auth/login",
        {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ email, password: "Test-only-pass-123!" }),
        },
      );
      assert.equal(response.status, 200, await response.text());
      const setCookie = response.headers.get("set-cookie");
      assert.match(setCookie, /HttpOnly/);
      assert.match(setCookie, /Secure/);
      assert.match(setCookie, /SameSite=Lax/);
      assert.match(setCookie, /Max-Age=2592000/);
      return setCookie.split(";")[0];
    };
    try {
      const forged = Buffer.from("2:superadmin:123").toString("base64");
      assert.equal(
        (
          await call("/api/auth/me", {
            headers: { authorization: `Bearer ${forged}` },
          })
        ).status,
        401,
      );
      assert.equal(
        (
          await call("/api/app/me", {
            headers: {
              authorization: `Bearer ${Buffer.from("10:client:123").toString("base64")}`,
            },
          })
        ).status,
        401,
      );
      let cookie = await login("mentor1@example.invalid");
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        200,
      );
      assert.equal(
        (
          await call("/api/test/superadmin", {
            headers: { cookie, authorization: `Bearer ${forged}` },
          })
        ).status,
        403,
      );
      assert.equal(
        (await call("/api/app/me", { headers: { cookie } })).status,
        401,
      );
      const changeAccess = (cookie, enabled, id = 10) =>
        call(`/api/superadmin/app-access/${id}/access`, {
          method: "PATCH",
          headers: { cookie, "content-type": "application/json" },
          body: JSON.stringify({ enabled }),
        });
      assert.equal((await changeAccess(cookie, false)).status, 403);
      const query = globalThis.__sessionPool.query;
      globalThis.__sessionPool.query = async () => {
        throw Error("simulated database outage");
      };
      const outage = await call("/api/auth/me", { headers: { cookie } });
      assert.equal(outage.status, 503);
      assert.equal(outage.headers.get("set-cookie"), null);
      globalThis.__sessionPool.query = query;
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        200,
      );
      const sessionRows = (await engine.query("SELECT * FROM browser_sessions"))
        .rows;
      assert.equal(sessionRows.length, 1);
      assert.notEqual(sessionRows[0].token_hash, cookie.split("=")[1]);
      await engine.exec(
        "UPDATE browser_sessions SET last_seen_at=now()-interval '2 days'",
      );
      assert.match(
        (await call("/api/auth/me", { headers: { cookie } })).headers.get(
          "set-cookie",
        ),
        /Max-Age=/,
      );
      assert.equal(
        (
          await call("/api/auth/logout", {
            method: "POST",
            headers: { cookie, origin: "https://attacker.invalid" },
          })
        ).status,
        403,
      );
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        200,
      );
      await engine.exec("UPDATE users SET password='changed' WHERE id=1");
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        401,
      );
      cookie = await login("superadmin2@example.invalid");
      assert.equal(
        (await call("/api/test/superadmin", { headers: { cookie } })).status,
        200,
      );
      const clientCookie = await login("client@example.invalid", true);
      assert.equal((await call("/api/client/session-test", { headers: { cookie: clientCookie } })).status, 200);
      assert.equal((await call("/api/client/session-test", { headers: { cookie } })).status, 401);

      assert.equal(
        (await call("/api/app/me", { headers: { cookie: clientCookie } }))
          .status,
        200,
      );
      assert.equal(
        (
          await call("/api/app/session-test", {
            headers: { cookie: clientCookie },
          })
        ).status,
        200,
      );
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie: clientCookie } }))
          .status,
        401,
      );
      // Audit storage failures must roll back the access change.
      await engine.exec("ALTER TABLE app_access_audit RENAME TO unavailable_audit");
      assert.equal((await changeAccess(cookie, false)).status, 500);
      await engine.exec("ALTER TABLE unavailable_audit RENAME TO app_access_audit");
      assert.equal((await call("/api/app/me", { headers: { cookie: clientCookie } })).status, 200);

      const accessSocket = new WebSocket(
        `ws://127.0.0.1:${server.address().port}/api/ws`,
        { headers: { cookie: clientCookie } },
      );
      await new Promise(resolve => accessSocket.once("message", resolve));
      const disconnected = new Promise(resolve => accessSocket.once("close", resolve));
      const me = () => call("/api/app/me", { headers: { cookie: clientCookie } });
      const before = await (await me()).json();
      assert.equal((await changeAccess(cookie, false, 11)).status, 409);
      assert.equal((await changeAccess(cookie, false)).status, 200);
      assert.equal(await disconnected, 4003);
      assert.equal((await changeAccess(cookie, false)).status, 409);
      for (const path of ["/api/app/me", "/api/app/session-test", "/api/client/session-test"]) {
        const denied = await call(path, { headers: { cookie: clientCookie } });
        assert.equal(denied.status, 403);
        assert.equal((await denied.json()).code, "APP_ACCESS_DEACTIVATED");
      }
      const deniedLogin = await call("/api/app/login", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ email: "client@example.invalid", password: "Test-only-pass-123!" }),
      });
      assert.equal(deniedLogin.status, 403);
      assert.equal(deniedLogin.headers.get("set-cookie"), null);
      assert.equal((await changeAccess(cookie, true)).status, 200);
      assert.deepEqual(await (await me()).json(), before);
      const audit = await engine.query("SELECT actor_id,client_id,previous_enabled,enabled FROM app_access_audit ORDER BY id");
      assert.deepEqual(audit.rows, [
        { actor_id: 2, client_id: 10, previous_enabled: true, enabled: false },
        { actor_id: 2, client_id: 10, previous_enabled: false, enabled: true },
      ]);

      // Simulate another API process committing a restriction without a local close event.
      const remote = new WebSocket(
        `ws://127.0.0.1:${server.address().port}/api/ws`,
        { headers: { cookie: clientCookie } },
      );
      await new Promise(resolve => remote.once("message", resolve));
      const allowedMessage = new Promise(resolve => remote.once("message", resolve));
      api.broadcastToClient(10, { type: "allowed" });
      assert.deepEqual(JSON.parse((await allowedMessage).toString()), { type: "allowed" });
      const received = [];
      remote.on("message", data => received.push(data));
      const remoteClosed = new Promise(resolve => remote.once("close", resolve));
      await engine.exec("UPDATE app_access SET app_access_enabled=false WHERE id=10");
      api.broadcastToClient(10, { type: "test" });
      assert.equal(await remoteClosed, 4003);
      assert.deepEqual(received, []);
      await engine.exec("UPDATE app_access SET app_access_enabled=true WHERE id=10");

      const socket = new WebSocket(
        `ws://127.0.0.1:${server.address().port}/api/ws`,
        { headers: { cookie: clientCookie } },
      );
      const message = await new Promise((resolve, reject) => {
        socket.once("message", (data) => resolve(JSON.parse(data.toString())));
        socket.once("error", reject);
      });
      assert.equal(message.clientId, 10);
      const closed = new Promise((resolve) =>
        socket.once("close", (code) => resolve(code)),
      );
      const forgedSocket = new WebSocket(
        `ws://127.0.0.1:${server.address().port}/api/ws?token=${forged}`,
      );
      assert.equal(
        await new Promise((resolve) =>
          forgedSocket.once("close", (code) => resolve(code)),
        ),
        1008,
      );
      const both = cookie + "; " + clientCookie;
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie: both } })).status,
        200,
      );
      assert.equal(
        (await call("/api/app/me", { headers: { cookie: both } })).status,
        200,
      );
      const logout = await call("/api/auth/logout", {
        method: "POST",
        headers: { cookie: both },
      });
      assert.equal(logout.status, 200);
      assert.equal(await closed, 1008);
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie: both } })).status,
        401,
      );
      assert.equal(
        (await call("/api/app/me", { headers: { cookie: both } })).status,
        401,
      );
      cookie = await login("superadmin2@example.invalid");
      await engine.exec(
        "UPDATE browser_sessions SET expires_at=now()-interval '1 second'",
      );
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        401,
      );
      cookie = await login("superadmin2@example.invalid");
      await engine.exec(
        "UPDATE browser_sessions SET absolute_expires_at=now()-interval '1 second'",
      );
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        401,
      );
      cookie = await login("superadmin2@example.invalid");
      await engine.exec(
        "DELETE FROM browser_sessions WHERE kind='portal' AND account_id=2",
      );
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        401,
      );
      cookie = await login("superadmin2@example.invalid");
      await engine.exec("UPDATE users SET status='suspended' WHERE id=2");
      assert.equal(
        (await call("/api/auth/me", { headers: { cookie } })).status,
        401,
      );
      const pending = await login("pending@example.invalid", true);
      assert.equal(
        (await call("/api/app/me", { headers: { cookie: pending } })).status,
        200,
      );
      assert.equal(
        (await call("/api/app/session-test", { headers: { cookie: pending } }))
          .status,
        401,
      );
    } finally {
      for (const socket of wss.clients) socket.terminate();
      await new Promise((r) => wss.close(r));
      await new Promise((r) => server.close(r));
      await engine.close();
    }
  },
);

test(
  "Pages origins allow portal and app authentication and reject lookalikes",
  {
    timeout: 30000,
    skip: !process.env.PGLITE_MODULE,
  },
  async (t) => {
    const { app, engine } = await sessionFixture();
    const server = app.listen(0, "127.0.0.1");
    await new Promise((resolve) => server.once("listening", resolve));
    t.after(async () => {
      await new Promise((resolve) => server.close(resolve));
      await engine.close();
    });
    const call = (path, options) =>
      fetch(`http://127.0.0.1:${server.address().port}${path}`, options);
    const previous = process.env.PUBLIC_WEBSITE_ORIGIN;
    process.env.PUBLIC_WEBSITE_ORIGIN = "https://eacloudhoster.online";
    t.after(() => {
      if (previous === undefined) delete process.env.PUBLIC_WEBSITE_ORIGIN;
      else process.env.PUBLIC_WEBSITE_ORIGIN = previous;
    });
    for (const host of [
      "eahost.co.za",
      "www.eahost.co.za",
      "eacloudhoster.online",
    ]) {
      const origin = "https://" + host;
      const headers = { origin, "content-type": "application/json" };
      const preflight = await call("/api/auth/login", {
        method: "OPTIONS",
        headers: { origin, "access-control-request-method": "POST" },
      });
      assert.equal(preflight.status, 204);
      assert.equal(
        preflight.headers.get("access-control-allow-origin"),
        origin,
      );
      for (const kind of ["auth", "app"]) {
        const password = "Test-only-pass-123!";
        const registered = await call(`/api/${kind}/register`, {
          method: "POST",
          headers,
          body: JSON.stringify({
            email: `${kind}-${host}@example.invalid`,
            password,
            firstName: "Test",
            lastName: "Account",
            mentorName: host,
          }),
        });
        assert.equal(registered.status, 201, await registered.text());
        const signedIn = await call(`/api/${kind}/login`, {
          method: "POST",
          headers,
          body: JSON.stringify({
            email:
              kind === "auth"
                ? "superadmin2@example.invalid"
                : "client@example.invalid",
            password,
          }),
        });
        assert.equal(signedIn.status, 200, await signedIn.text());
        const cookie = signedIn.headers.get("set-cookie").split(";")[0];
        assert.equal(
          (await call(`/api/${kind}/me`, { headers: { cookie } })).status,
          200,
        );
      }
    }
    for (const origin of [
      "null",
      "http://eahost.co.za",
      "https://eahost.co.za:8443",
      "https://eahost.co.za.attacker.invalid",
    ]) {
      const denied = await call("/api/auth/login", {
        method: "POST",
        headers: { origin, "x-forwarded-host": "eahost.co.za" },
      });
      assert.equal(denied.status, 403);
      assert.equal(denied.headers.has("access-control-allow-origin"), false);
    }
  },
);

test("client registration recovers after schema repair and distinguishes saved accounts", {
  timeout: 30000,
  skip: !process.env.PGLITE_MODULE,
}, async (t) => {
  const { app, engine } = await sessionFixture();
  const server = app.listen(0, "127.0.0.1");
  await new Promise((resolve) => server.once("listening", resolve));
  t.after(async () => {
    await new Promise((resolve) => server.close(resolve));
    await engine.close();
  });
  const post = (action, email) => fetch(
    `http://127.0.0.1:${server.address().port}/api/app/${action}`, {
      method: "POST",
      headers: { origin: "https://eahost.co.za", "content-type": "application/json" },
      body: JSON.stringify({ email, password: "Test-only-pass-123!", firstName: "New", lastName: "Client" }),
    });
  const email = "repair@example.invalid";
  await engine.exec("ALTER TABLE app_access RENAME COLUMN app_access_enabled TO hidden_for_test");
  for (const action of ["register", "login"]) {
    const response = await post(action, email);
    assert.equal(response.status, 503);
    assert.equal((await response.json()).code, "SESSION_STORAGE_SCHEMA_UNAVAILABLE");
  }
  const { readFileSync } = await import("node:fs");
  await engine.exec(readFileSync("migrations/20261223_app_access_control.sql", "utf8"));
  assert.equal((await post("register", email)).status, 201);
  assert.equal((await post("login", email)).status, 200);
  await engine.exec("ALTER TABLE browser_sessions RENAME TO unavailable_for_test");
  const saved = "saved@example.invalid";
  const failed = await post("register", saved);
  assert.equal(failed.status, 503);
  assert.equal((await failed.json()).code, "ACCOUNT_SAVED_SESSION_FAILED");
  assert.equal(failed.headers.has("set-cookie"), false);
  await engine.exec("ALTER TABLE unavailable_for_test RENAME TO browser_sessions");
  assert.equal((await post("register", saved)).status, 409);
  assert.equal((await post("login", saved)).status, 200);
});
