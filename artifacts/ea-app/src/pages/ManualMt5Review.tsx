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
  const [statusError, setStatusError] = useState("");
  const version = useRef(0);
  const refetch = useCallback(async () => {
    const id = ++version.current;
    try {
      const res = await fetch(path, {
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        if (version.current === id)
          setStatusError(
            res.status === 401
              ? "Sign in again and check your app licence."
              : res.status === 403
                ? "Review access denied. Check your app access."
                : body?.code === "MT5_REVIEW_SCHEMA_MISSING"
                  ? "Manual review setup is incomplete. Contact support with code MT5_REVIEW_SCHEMA_MISSING."
                  : res.status === 404
                    ? "Manual review is unavailable on this server. Contact support."
                    : "Review service unavailable. Refresh to retry.",
          );
        return;
      }
      const rows = await res.json();
      if (version.current === id) {
        if (!Array.isArray(rows)) throw Error();
        setData(rows);
        setStatusError("");
      }
    } catch {
      if (version.current === id)
        setStatusError(
          "Could not reach the review service. Check your connection and refresh.",
        );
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
        Request a Super Admin review of your broker, account number and server.
        This does not sign you in or start trading. Enter your password only in
        MT5.
      </p>
      <button
        type="button"
        disabled={busy || !!statusError || !data}
        onClick={send}
        className="mt5-connect-button"
      >
        {busy ? "Submitting…" : "Request verification"}
      </button>
      {(error || statusError) && <p role="alert">{statusError || error}</p>}
      <button
        type="button"
        className="underline"
        onClick={() => void refetch()}
      >
        Refresh status
      </button>
      {!statusError &&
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
            {row.status === "pending" && (
              <details className="my-2">
                <summary className="cursor-pointer underline">
                  Sign in for manual verification
                </summary>
                <p>
                  Arrange a check with support. On a trusted, unused MT5 desktop
                  terminal with Algo Trading off, open File → Login to Trade
                  Account.
                </p>
                <p>
                  Enter login {row.login}, select {row.server} and type your MT5
                  password yourself. Leave Save password unchecked. Never send
                  your password to support.
                </p>
                <p>
                  Show the reviewer the connected account and server after
                  signing in. This check does not connect a separate hosting
                  terminal.
                </p>
              </details>
            )}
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
