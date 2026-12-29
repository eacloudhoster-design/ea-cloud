import { Router } from "express";
import { randomUUID } from "node:crypto";
import { pool } from "@workspace/db";
import { requireSuperAdmin, type AuthRequest } from "../middlewares/auth";
import { requireAppSession } from "../middlewares/app-session";
import { reviewBrokers } from "../../../../lib/mt5-ui/supported-brokers.mjs";

// Review records carry no broker credential, session binding or execution grant.
const router = Router();
const fields = `r.id,r.broker,r.login,r.server,r.submitted_at,
 CASE WHEN r.failed_at IS NOT NULL THEN 'failed'
 WHEN r.approved_at IS NOT NULL THEN 'provisional' ELSE 'pending' END AS status`;
const clientPath = "/app/manual-mt5";
const adminPath = "/superadmin/manual-mt5";
router.get(clientPath, requireAppSession, async (req: any, res) => {
  const result = await pool.query(
    `SELECT ${fields} FROM manual_mt5_reviews r
 WHERE client_id=$1 ORDER BY submitted_at DESC`,
    [req.clientId],
  );
  res.json(result.rows);
});
router.post(clientPath, requireAppSession, async (req: any, res) => {
  const { broker, login, server } = req.body ?? {};
  if (
    !reviewBrokers.some(({ id }) => id === broker) ||
    typeof login !== "string" ||
    !/^\d{1,16}$/.test(login) ||
    !Number.isSafeInteger(Number(login)) ||
    Number(login) < 1 ||
    typeof server !== "string" ||
    !/^[a-z0-9][a-z0-9 ._()-]{0,255}$/i.test(server.trim()) ||
    Object.keys(req.body).some(
      (k) => !["broker", "login", "server"].includes(k),
    )
  ) {
    res
      .status(400)
      .json({ error: "Check your broker, account number and server." });
    return;
  }
  const result = await pool.query(
    `INSERT INTO manual_mt5_reviews AS r(id,client_id,broker,login,server)
 VALUES($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING RETURNING ${fields}`,
    [randomUUID(), req.clientId, broker, String(Number(login)), server.trim()],
  );
  if (!result.rows.length) {
    res.status(409).json({ error: "This account already has an open review." });
    return;
  }
  res.status(201).json(result.rows[0]);
});
router.get(adminPath, requireSuperAdmin, async (_req, res) => {
  const result =
    await pool.query(`SELECT ${fields}, a.email FROM manual_mt5_reviews r
 JOIN app_access a ON a.id=r.client_id
 ORDER BY (r.failed_at IS NULL AND r.approved_at IS NULL) DESC,r.submitted_at DESC`);
  res.setHeader("Cache-Control", "no-store");
  res.json(result.rows);
});
router.patch(
  adminPath + "/:id",
  requireSuperAdmin,
  async (req: AuthRequest, res) => {
    const { decision, expected } = req.body ?? {};
    if (
      !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(
        String(req.params.id),
      ) ||
      !["pending", "provisional"].includes(expected) ||
      !(
        decision === "failed" ||
        (decision === "provisional" && expected === "pending")
      )
    ) {
      res.status(400).json({ error: "Invalid review decision." });
      return;
    }
    const change =
      decision === "failed"
        ? "failed_by=$2,failed_at=now()"
        : "approved_by=$2,approved_at=now()";
    const result = await pool.query(
      `UPDATE manual_mt5_reviews AS r SET ${change}
 WHERE r.id=$1 AND failed_at IS NULL AND (approved_at IS NULL)=$3
 RETURNING ${fields}`,
      [req.params.id, req.userId, expected === "pending"],
    );
    if (!result.rows.length) {
      res
        .status(409)
        .json({ error: "Review changed. Refresh before continuing." });
      return;
    }
    res.json(result.rows[0]);
  },
);
export default router;

router.use(
  (
    error: unknown,
    req: import("express").Request,
    res: import("express").Response,
    next: import("express").NextFunction,
  ) => {
    if (res.headersSent) {
      next(error);
      return;
    }
    const missingTable = (error as { code?: string })?.code === "42P01";
    const code = missingTable
      ? "MT5_REVIEW_SCHEMA_MISSING"
      : "MT5_REVIEW_UNAVAILABLE";
    req.log?.error(
      { event: "manual_review_unavailable", code },
      "MT5 review unavailable",
    );
    res.status(503).json({ code, error: "Review service unavailable." });
  },
);
