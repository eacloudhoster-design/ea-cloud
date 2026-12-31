import { useEffect, useState } from "react";

export type Review = {
  id: string;
  broker: string;
  login: string;
  server: string;
  status: "pending" | "provisional" | "verified" | "failed";
};

const labels = {
  pending: "Awaiting mentor verification. Trading has not started.",
  provisional: "Provisionally approved. Trading is not active.",
  verified: "Manually verified. Live MT5 status is separate.",
  failed: "Account rejected. Check your MT5 details and try again.",
};

export default function ManualMt5Review({
  submitted,
  connected,
  onRows,
}: {
  submitted: Review | null;
  onRows: (rows: Review[]) => void;
  connected: { login: string; server: string } | null;
}) {
  const [rows, setRows] = useState<Review[]>([]);
  useEffect(() => { onRows(rows); }, [rows, onRows]);
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    if (submitted)
      setRows((current) => [
        submitted,
        ...current.filter((row) => row.id !== submitted.id),
      ]);
    async function refresh() {
      try {
        if (document.hidden) return;
        const response = await fetch("/api/app/manual-mt5", {
          cache: "no-store",
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(10000),
          ]),
        });
        if (!response.ok) {
          if ([401, 403].includes(response.status)) setRows([]);
          return;
        }
        const data = await response.json();
        if (!controller.signal.aborted && Array.isArray(data)) setRows(data);
      } catch {
        // Retain the last acknowledged review through transient network failures.
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(refresh, 20000);
      }
    }
    void refresh();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [submitted]);

  // The API returns newest first. A resubmission supersedes earlier decisions.
  const seen = new Set<string>();
  return (
    <>
      {rows.map((row) => {
        const key = JSON.stringify([
          row.broker,
          row.login,
          row.server.toLowerCase(),
        ]);
        if (seen.has(key)) return null;
        seen.add(key);
        if (
          connected?.login === row.login &&
          connected.server.toLowerCase() === row.server.toLowerCase()
        )
          return null;
        return (
          <p
            role="status"
            key={row.id}
            className="text-center text-sm text-white break-words"
          >
            #{row.login} · {row.server} — {labels[row.status]}
          </p>
        );
      })}
    </>
  );
}
