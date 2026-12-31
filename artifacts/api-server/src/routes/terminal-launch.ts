import { Router } from "express";
import { randomBytes } from "node:crypto";
import { pool } from "@workspace/db";
import { requireAppSession } from "../middlewares/app-session";
import { requireSuperAdmin, type AuthRequest } from "../middlewares/auth";

// Ephemeral by design. Restart or a different API instance requires fresh consent.
type Grant = {
  client: number;
  until: number;
  ticket?: string;
  admin?: number;
  expires?: number;
};
const grants = new Map<string, Grant>();
function current(id: string) {
  const grant = grants.get(id);
  if (grant && grant.until > Date.now()) return grant;
  grants.delete(id);
  return undefined;
}
async function account(id: string, client: number) {
  if (!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id)) return;
  const result = await pool.query(
    `SELECT r.broker,r.login,r.server FROM manual_mt5_reviews r
    JOIN app_access a ON a.id=r.client_id
    WHERE r.id=$1 AND r.client_id=$2 AND r.failed_at IS NULL
    AND a.app_access_enabled=true AND a.status='approved'`,
    [id, client],
  );
  return result.rows[0];
}

const router = Router();
router.post(
  "/app/manual-mt5/:id/launch-consent",
  requireAppSession,
  async (req: any, res) => {
    const id = String(req.params.id);
    if (
      typeof req.body?.allow !== "boolean" ||
      !(await account(id, req.clientId))
    ) {
      res.sendStatus(404);
      return;
    }
    const grant = { client: req.clientId, until: Date.now() + 300000 };
    if (req.body.allow) {
      grants.set(id, grant);
      setTimeout(() => {
        if (grants.get(id) === grant) grants.delete(id);
      }, 300000).unref();
    } else grants.delete(id);
    req.log?.info(
      { event: "terminal_launch_consent", reviewId: id, allow: req.body.allow },
      "MT5 launch permission",
    );
    res.json({ until: req.body.allow ? grant.until : null });
  },
);

router.post(
  "/superadmin/manual-mt5/:id/launch",
  requireSuperAdmin,
  async (req: AuthRequest, res) => {
    const id = String(req.params.id);
    const grant = current(id);
    res.setHeader("Cache-Control", "no-store");
    if (!grant || !(await account(id, grant.client)) || current(id) !== grant) {
      res.status(409).json({ code: "OWNER_CONSENT_REQUIRED" });
      return;
    }
    // Reissuing invalidates any unredeemed link for this review.
    grant.ticket = randomBytes(32).toString("hex");
    grant.expires = Math.min(grant.until, Date.now() + 60000);
    grant.admin = req.userId;
    res.json({ ticket: grant.ticket });
  },
);

router.post("/terminal-launch/redeem", async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  const token = req.body?.ticket;
  if (typeof token === "string" && /^[a-f0-9]{64}$/.test(token)) {
    for (const [id, grant] of grants) {
      if (
        grant.ticket !== token ||
        !grant.expires ||
        grant.expires <= Date.now()
      )
        continue;
      // Claim synchronously before the first await to prevent concurrent replay.
      grants.delete(id);
      const row = await account(id, grant.client);
      if (row && grant.expires > Date.now()) {
        req.log?.info(
          {
            event: "terminal_launch_redeemed",
            reviewId: id,
            adminId: grant.admin,
          },
          "MT5 launch redeemed",
        );
        res.json(row);
        return;
      }
      break;
    }
  }
  res.sendStatus(403);
});
export default router;
