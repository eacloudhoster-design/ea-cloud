import test from "node:test";
import assert from "node:assert/strict";
import { once } from "node:events";
import { websiteUrl, browserOrigins, allowCorsOrigin } from "../../artifacts/api-server/src/lib/website-origins.ts";
import { sessionFixture } from "./helpers/browser-session-fixture.mjs";
import { onRequest } from "../../functions/api/[[path]].js";

const next = "https://eahost.co.za";
const legacy = "https://eacloudhoster.online";
const invalid = ["https://eahost.co.za.example.invalid", "http://eahost.co.za", "null"];
test("exact dual origins and independent customer email cutover", () => {
  for (const origin of [next, legacy, ...invalid]) {
    const expected = [next, legacy].includes(origin);
    assert.equal(browserOrigins().includes(origin), expected);
    assert.equal(browserOrigins("privacy").includes(origin), expected);
    allowCorsOrigin(origin, (err, allowed) => { assert.ifError(err); assert.equal(allowed, expected); });
  }
  process.env.PUBLIC_WEBSITE_ORIGIN = legacy;
  try {
    for (const origin of [legacy, next, invalid[0]]) {
      process.env.CUSTOMER_WEBSITE_ORIGIN = origin;
      for (const path of ["/admin/login", "/ea-app/"]) {
        assert.equal(websiteUrl(path), (origin === next ? next : legacy) + path);
      }
    }
  } finally {
    delete process.env.CUSTOMER_WEBSITE_ORIGIN;
    delete process.env.PUBLIC_WEBSITE_ORIGIN;
  }
});

test("Pages forwards browser origins to the same API without a redirect", async t => {
  const upstream = "https://backend.example.invalid";
  const mock = t.mock.method(globalThis, "fetch", async () => Response.json({ ok: true }));
  for (const origin of [next, legacy]) {
    const request = new Request(origin + "/api/app/login", { method: "POST", headers: { Origin: origin } });
    const response = await onRequest({ request, env: { BACKEND_ORIGIN: upstream } });
    assert.equal(response.status, 200);
    const [sent] = mock.mock.calls.at(-1).arguments;
    assert.equal(sent.url, upstream + "/api/app/login");
    assert.equal(sent.headers.get("origin"), origin);
  }
});

test("client registration and sign-in on both hosts retain host-only cookies",
  { skip: !process.env.PGLITE_MODULE }, async () => {
    const { app, engine } = await sessionFixture();
    const server = app.listen(0, "127.0.0.1");
    await once(server, "listening");
    try {
      for (const origin of [next, legacy, ...invalid]) {
        const trusted = [next, legacy].includes(origin);
        const account = { firstName: "Local", lastName: "Test", email: "user@" + new URL(trusted ? origin : legacy).hostname + ".invalid", password: "local-test-only" };
        for (const action of ["register", "login"]) {
          const response = await fetch("http://127.0.0.1:" + server.address().port + "/api/app/" + action, {
            method: "POST", headers: { Origin: origin, "Content-Type": "application/json" }, body: JSON.stringify(account),
          });
          assert.equal(response.status, trusted ? (action === "register" ? 201 : 200) : 403);
          if (trusted) {
            const cookie = response.headers.get("set-cookie");
            assert.match(cookie, /HttpOnly; Secure; SameSite=Lax/i);
            assert.doesNotMatch(cookie, /Domain=/i);
          }
        }
      }
    } finally {
      server.close();
      await engine.close();
    }
  });
