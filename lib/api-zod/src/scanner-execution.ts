import { z } from "zod";
// Bound receipts from the account-scoped durable scanner sender.
export const scannerExecutionReceiptSchema = z.object({
  scanId: z.string().uuid(), requestId: z.string().uuid(), brokerConfirmed: z.literal(true),
  requestedPositions: z.number().int().min(1),
  outcomes: z.array(z.discriminatedUnion("status", [
    z.object({ position: z.number().int().min(1), status: z.literal("accepted"), ticket: z.string().regex(/^[1-9][0-9]*$/).max(30), executionPrice:z.number().positive().finite().optional(),suggestedEntry:z.number().positive().nullable().optional(),riskRewardRatio:z.number().nonnegative().finite().optional(),comment:z.string().max(100).optional() }).strict(),
    z.object({ position: z.number().int().min(1), status: z.literal("rejected"), reason: z.string().max(300).optional() }).strict(),
  ])).min(1),
}).strict().superRefine((value, ctx) => {
  if (value.outcomes.length !== value.requestedPositions || new Set(value.outcomes.map(o => o.position)).size !== value.requestedPositions || value.outcomes.some(o => o.position > value.requestedPositions))
    ctx.addIssue({ code: "custom", path: ["outcomes"], message: "Every explicitly confirmed position needs exactly one outcome." });
});
