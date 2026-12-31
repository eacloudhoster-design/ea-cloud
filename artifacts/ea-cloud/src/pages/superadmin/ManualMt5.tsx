import { supportedMt5Brokers } from "../../../../../lib/mt5-ui/supported-brokers.mjs";
import { terminalCheck } from "../../../../../lib/mt5-ui/terminal-check.mjs";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";

type Review = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  broker: string;
  login: string;
  server: string;
  status: "pending" | "provisional" | "verified" | "failed";
  submitted_at: string;
};
const labels = {
  pending: "Awaiting verification",
  provisional: "Provisionally approved",
  verified: "Manually verified",
  failed: "Verification failed",
};
const path = "/api/superadmin/manual-mt5";
function TerminalCheck({ login, server }: Review) {
  const source = terminalCheck(login, server);
  if (!source) return null;
  return (
    <details className="mb-3">
      <summary className="cursor-pointer underline">
        Check an already signed-in MT5 terminal
      </summary>
      <p>
        Save the script in File → Open Data Folder → MQL5 → Scripts. Compile in
        MetaEditor and run from Navigator → Scripts on a chart. Keep Algo
        Trading off. Compare the local result with this request before deciding.
        Nothing is sent back automatically.
      </p>
      <a
        className="underline"
        download={`EAHostCheck-${login}.mq5`}
        href={`data:text/plain;charset=utf-8,${encodeURIComponent(source)}`}
      >
        Download read-only MT5 check
      </a>
    </details>
  );
}

export default function ManualMt5() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const {
    data,
    isError,
    error: loadError,
    refetch,
  } = useQuery<Review[]>({
    queryKey: [path],
    retry: false,
    refetchInterval: 5000,
    queryFn: async () => {
      const response = await fetch(path, {
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw Error(
          body?.code === "MT5_REVIEW_SCHEMA_MISSING"
            ? "Run node lib/db/setup-mt5-reviews.mjs against the API database, then refresh."
            : "Review list unavailable.",
        );
      }
      return response.json();
    },
  });
  async function launch(row: Review) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(path + "/" + row.id + "/launch", {
        method: "POST",
        signal: AbortSignal.timeout(10000),
      });
      if (response.status === 409) {
        setError(
          "Ask the account owner to tap Allow MT5 launch in the MetaTrader tab. Try again within five minutes.",
        );
        return;
      }
      if (!response.ok) throw Error();
      const { ticket } = await response.json();
      if (!/^[a-f0-9]{64}$/.test(ticket)) throw Error();
      window.location.href = "eahostmt5://launch/" + ticket;
    } catch {
      setError(
        "Could not start the connector. Check your session and Windows installation.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function decide(
    row: Review,
    decision: "provisional" | "verified" | "failed",
  ) {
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
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw Error(
          body?.code === "MT5_REVIEW_SCHEMA_MISSING"
            ? "Run node lib/db/setup-mt5-reviews.mjs against the API database, then refresh."
            : "Review list unavailable.",
        );
      }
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
        Ask the owner to sign in directly in MT5 and show the connected account
        and server. Never request their password. Approval does not activate
        trading or confirm live connectivity.
      </p>
      <a className="mr-4 underline" href="/ea-host-connector.zip" download>
        Download Windows connector
      </a>
      <Button variant="outline" onClick={() => void refetch()}>
        Refresh
      </Button>
      {(error || isError) && (
        <p role="alert">{isError ? loadError?.message : error}</p>
      )}
      {!isError && data?.length === 0 && <p>No requests yet.</p>}
      {!isError &&
        data?.map((row) => (
          <div
            key={row.id}
            className="mt-3 border-t border-white/10 pt-3 break-words"
          >
            <strong>
              {row.first_name} {row.last_name}
            </strong>
            <p>{row.email}</p>
            <dl className="my-3 grid gap-3 sm:grid-cols-3">
              <div>
                <dt className="text-white/70">Broker</dt>
                <dd>
                  {supportedMt5Brokers.find((b) => b.id === row.broker)?.name ??
                    row.broker}
                </dd>
              </div>
              <div>
                <dt className="text-white/70">MT5 account number</dt>
                <dd className="select-all">{row.login}</dd>
              </div>
              <div>
                <dt className="text-white/70">Server</dt>
                <dd className="select-all">{row.server}</dd>
              </div>
            </dl>
            <p className="mb-2 text-white/70">
              {labels[row.status]} · Submitted{" "}
              {new Date(row.submitted_at).toLocaleString()}
            </p>
            {row.status === "pending" && <TerminalCheck {...row} />}
            <div className="flex flex-wrap gap-2">
              {row.status !== "failed" && (
                <Button disabled={busy} onClick={() => launch(row)}>
                  Open in MT5
                </Button>
              )}
              {row.status === "pending" && (
                <Button
                  disabled={busy}
                  onClick={() => decide(row, "provisional")}
                >
                  Approve provisionally
                </Button>
              )}
              {(row.status === "pending" || row.status === "provisional") && (
                <Button disabled={busy} onClick={() => decide(row, "verified")}>
                  Confirm manual verification
                </Button>
              )}
              {row.status !== "failed" && row.status !== "verified" && (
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
