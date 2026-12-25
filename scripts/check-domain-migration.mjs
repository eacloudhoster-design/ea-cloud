// Read-only public checks. Requires Node 22+ and unrestricted public DNS/HTTPS.
import { Resolver, resolve4 } from "node:dns/promises";
import https from "node:https";
const host = "eahost.co.za";
const expected = ["diana.ns.cloudflare.com", "tate.ns.cloudflare.com"];
const target = "ea-cloud-website.pages.dev";
let failed = false;
function report(name, result, valid) {
  console.log(valid ? "OK" : "CHECK", name, result);
  if (!valid) failed = true;
}
async function dns(server, label) {
  const resolver = new Resolver({ timeout: 3500, tries: 2 });
  resolver.setServers([server]);
  await Promise.all(["NS", "A", "AAAA", "CNAME", "CAA"].map(async type => {
    const name = label + " " + type;
    try {
      const answer = await resolver.resolve(host, type);
      const valid = type === "NS" ? expected.every(ns => answer.includes(ns)) && answer.length === 2 :
        type === "CNAME" ? answer.includes(target) : answer.length > 0;
      report(name, answer, valid);
    } catch (e) {
      // Cloudflare flattens apex CNAMEs. AAAA and CAA records are optional.
      report(name, e.code, e.code === "ENODATA" && ["CNAME","AAAA","CAA"].includes(type));
    }
  }));
}
async function authoritative(ns) {
  try {
    const [address] = await resolve4(ns);
    await dns(address, ns);
  } catch (e) { report(ns, e.code, false); }
}
function probe(domain, path) {
  return new Promise(resolve => {
    const name = domain + path;
    const req = https.get({ hostname: domain, path, signal: AbortSignal.timeout(20000) }, res => {
      const cert = res.socket.getPeerCertificate();
      const ok = res.statusCode === 200;
      if (path === "/") report(domain + " TLS", cert.valid_to, res.socket.authorized);
      if (path !== "/build-info.json") {
        report(name, res.statusCode, ok && (path === "/api/healthz" ?
          /json/.test(res.headers["content-type"]) : /html/.test(res.headers["content-type"])));
        res.resume();
        resolve();
        return;
      }
      let body = "";
      res.on("data", chunk => { if (body.length < 64000) body += chunk; });
      res.on("end", () => {
        let commit;
        try { commit = JSON.parse(body).commit; } catch {}
        const valid = ok && /^[0-9a-f]{7,40}$/.test(commit);
        report(name, valid ? commit : res.statusCode, valid);
        resolve(valid ? commit : undefined);
      });
      res.on("error", e => { report(name, e.code, false); resolve(); });
    });
    req.on("error", e => { report(name, e.code, false); resolve(); });
  });
}
await Promise.all([
  ...["1.1.1.1","8.8.8.8","9.9.9.9"].map(server => dns(server, server)),
  ...expected.map(authoritative),
]);
const revisions = await Promise.all([host, "eacloudhoster.online", target].map(async domain => {
  const [revision] = await Promise.all(["/build-info.json","/","/ea-app/","/api/healthz"].map(path => probe(domain,path)));
  return revision;
}));
report("Pages revision parity", revisions, revisions.every(Boolean) && new Set(revisions).size === 1);
if (failed) process.exitCode = 1;
