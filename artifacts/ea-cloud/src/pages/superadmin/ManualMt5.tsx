import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";

type Review = {
  id: string;
  email: string;
  broker: string;
  login: string;
  server: string;
  status: "pending" | "provisional" | "failed";
  submitted_at: string;
};
const labels = {
  pending: "Awaiting verification",
  provisional: "Provisionally approved",
  failed: "Verification failed",
};
const path = "/api/superadmin/manual-mt5";
export default function ManualMt5() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { data, isError, refetch } = useQuery<Review[]>({
    queryKey: [path],
    retry: false,
    refetchInterval: 30000,
    queryFn: async () => {
      const response = await fetch(path, {
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) throw Error();
      return response.json();
    },
  });
  async function decide(row: Review, decision: "provisional" | "failed") {
    if (
      busy ||
      !window.confirm(
        `${labels[decision]} for #${row.login} on ${row.server}? This only updates the review. Trading stays unchanged.`,
      )
    )
      return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(path + "/" + row.id, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, expected: row.status }),
        signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) throw Error();
    } catch {
      setError(
        "Decision unconfirmed. Check the refreshed status before trying again.",
      );
    } finally {
      await refetch();
      setBusy(false);
    }
  }
  return (
    <details className="mb-5 rounded-xl border border-white/15 bg-white/5 p-4 text-sm">
      <summary className="cursor-pointer font-semibold">
        Manual MT5 verification{" "}
        {data &&
          `· ${data.filter((r) => r.status === "pending").length} awaiting review`}
      </summary>
      <p className="my-3 text-white/70">
        Verify the account in your terminal first. Approval does not activate
        trading or confirm live connectivity.
      </p>
      <Button variant="outline" onClick={() => void refetch()}>
        Refresh
      </Button>
      {(error || isError) && (
        <p role="alert">{isError ? "Review list unavailable." : error}</p>
      )}
      {!isError && data?.length === 0 && <p>No requests yet.</p>}
      {!isError &&
        data?.map((row) => (
          <div
            key={row.id}
            className="mt-3 border-t border-white/10 pt-3 break-words"
          >
            <strong>{row.email}</strong> · {row.broker} #{row.login} ·{" "}
            {row.server}
            <p className="mb-2 text-white/70">
              {labels[row.status]} · Submitted{" "}
              {new Date(row.submitted_at).toLocaleString()}
            </p>
            <div className="flex flex-wrap gap-2">
              {row.status === "pending" && (
                <Button
                  disabled={busy}
                  onClick={() => decide(row, "provisional")}
                >
                  Approve provisionally
                </Button>
              )}
              {row.status !== "failed" && (
                <Button
                  variant="destructive"
                  disabled={busy}
                  onClick={() => decide(row, "failed")}
                >
                  Verification failed
                </Button>
              )}
            </div>
          </div>
        ))}
    </details>
  );
}
