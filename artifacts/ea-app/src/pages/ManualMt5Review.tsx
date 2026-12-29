import { useState } from "react";
import { useEffect, useCallback, useRef } from "react";
type Review = {
  id: string;
  broker: string;
  login: string;
  server: string;
  status: "pending" | "provisional" | "failed";
};
const path = "/api/app/manual-mt5";
const labels = {
  pending: "Awaiting verification",
  provisional: "Provisionally approved",
  failed: "Verification failed",
};
export default function ManualMt5Review({
  broker,
  login,
  server,
}: {
  broker: string;
  login: string;
  server: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState<Review[]>();
  const [isError, setIsError] = useState(false);
  const version = useRef(0);
  const refetch = useCallback(async () => {
    const id = ++version.current;
    try {
      const res = await fetch(path, {
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (!res.ok) throw Error();
      const rows = await res.json();
      if (version.current === id) {
        setData(rows);
        setIsError(false);
      }
    } catch {
      if (version.current === id) setIsError(true);
    }
  }, []);
  useEffect(() => {
    void refetch();
    const timer = setInterval(() => {
      if (!document.hidden) void refetch();
    }, 20000);
    return () => {
      clearInterval(timer);
      version.current++;
    };
  }, [refetch]);
  async function send() {
    if (busy) return;
    if (!broker || !login.trim() || !server.trim()) {
      setError("Choose your broker and enter the account number and server.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await fetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          broker,
          login: login.trim(),
          server: server.trim(),
        }),
        signal: AbortSignal.timeout(10000),
      });
      if (!res.ok)
        setError(
          res.status === 409
            ? "This account already has an open review."
            : res.status === 400
              ? "Check the account number and server."
              : "Could not submit. Refresh your status.",
        );
    } catch {
      setError("Submission unconfirmed. Refresh to check before trying again.");
    } finally {
      await refetch();
      setBusy(false);
    }
  }
  return (
    <div className="space-y-3 text-sm text-white">
      <p>
        Share these account details with the Super Admin for manual review. No
        password is needed. This request does not connect MT5 or activate
        trading.
      </p>
      <button
        type="button"
        disabled={busy || isError || !data}
        onClick={send}
        className="mt5-connect-button"
      >
        {busy ? "Submitting…" : "Request verification"}
      </button>
      {(error || isError) && (
        <p role="alert">
          {isError ? "Verification status unavailable." : error}
        </p>
      )}
      <button
        type="button"
        className="underline"
        onClick={() => void refetch()}
      >
        Refresh status
      </button>
      {!isError &&
        data?.map((row) => (
          <div
            key={row.id}
            role="status"
            className="break-words rounded-xl border border-white/20 p-3"
          >
            <strong>{labels[row.status]}</strong>
            <p>
              {row.broker} #{row.login} · {row.server}
            </p>
            <p>
              {row.status === "failed"
                ? "Check the details and submit a new request."
                : "Trading has not been activated by this review."}
            </p>
          </div>
        ))}
    </div>
  );
}
