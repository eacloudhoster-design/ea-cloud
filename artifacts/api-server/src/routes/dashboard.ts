import { Router, type Response } from "express";
import { pool, db, licensesTable, clientsTable, activityTable, usersTable } from "@workspace/db";
import { eq, count, and } from "drizzle-orm";
import { analyticsPeriod, portalAnalyticsQuery } from "../lib/portal-analytics";
import { requireAuth, requireSuperAdmin, type AuthRequest } from "../middlewares/auth";

const router = Router();

async function sendAnalytics(req: AuthRequest, res: Response, mentorId: number | null) {
  const period = analyticsPeriod(req.query.period ?? "30D");
  if (!period) { res.status(400).json({ error: "Invalid analytics period" }); return; }
  res.setHeader("Cache-Control", "no-store");
  try {
    const { rows } = await pool.query(portalAnalyticsQuery, [mentorId, period.hours, period.bucket]);
    res.json(rows[0].analytics);
  } catch (err) {
    req.log.error({ err }, "Portal analytics unavailable");
    res.status(503).json({ error: "Analytics temporarily unavailable" });
  }
}

router.get("/dashboard/analytics", requireAuth, (req: AuthRequest, res) => {
  if (req.userRole !== "mentor" && req.userRole !== "admin") {
    res.status(403).json({ error: "Forbidden" });
    return;
  }
  return sendAnalytics(req, res, req.userId!);
});

router.get("/superadmin/dashboard/analytics", requireSuperAdmin, (req: AuthRequest, res) =>
  sendAnalytics(req, res, null),
);

router.get("/dashboard", requireAuth, async (req: AuthRequest, res) => {
  try {
    const mentorId = req.userId!;

    const [totalLicenses] = await db.select({ count: count() }).from(licensesTable).where(eq(licensesTable.mentorId, mentorId));
    const [activeLicenses] = await db.select({ count: count() }).from(licensesTable).where(and(eq(licensesTable.mentorId, mentorId), eq(licensesTable.status, "active")));
    const [totalClients] = await db.select({ count: count() }).from(clientsTable).where(eq(clientsTable.mentorId, mentorId));
    const [activeClients] = await db.select({ count: count() }).from(clientsTable).where(and(eq(clientsTable.mentorId, mentorId), eq(clientsTable.status, "active")));
    const [recentActivity] = await db.select({ count: count() }).from(activityTable).where(eq(activityTable.mentorId, mentorId));

    const [mentorRow] = await db.select({ licenseLimit: usersTable.licenseLimit }).from(usersTable).where(eq(usersTable.id, mentorId)).limit(1);
    const licenseLimit = mentorRow?.licenseLimit ?? 10;
    const usedCount = totalLicenses.count;
    const usagePercent = licenseLimit > 0 ? Math.round((Number(usedCount) / licenseLimit) * 100) : 0;

    res.json({
      totalClients: Number(totalClients.count),
      activeClients: Number(activeClients.count),
      totalLicenses: Number(totalLicenses.count),
      activeLicenses: Number(activeLicenses.count),
      connectedAccounts: Number(activeClients.count),
      recentActivityCount: Number(recentActivity.count),
      maxLicenses: licenseLimit,
      licenseUsagePercent: usagePercent,
    });
  } catch (err) {
    req.log.error({ err }, "GetDashboard error");
    res.status(500).json({ error: "Internal server error" });
  }
});

router.get("/dashboard/activity", requireAuth, async (req: AuthRequest, res) => {
  try {
    const activities = await db.select().from(activityTable)
      .where(eq(activityTable.mentorId, req.userId!))
      .orderBy(activityTable.createdAt)
      .limit(50);
    res.json(activities.map(a => ({
      id: a.id, type: a.type, description: a.description, createdAt: a.createdAt,
    })));
  } catch (err) {
    req.log.error({ err }, "GetActivity error");
    res.status(500).json({ error: "Internal server error" });
  }
});

export default router;
