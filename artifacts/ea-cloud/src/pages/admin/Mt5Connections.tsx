import {provisioningMessage} from '../../../../../lib/mt5-ui/provisioning-messages.mjs';
import { supportedMt5Brokers } from "../../../../../lib/mt5-ui/supported-brokers.mjs";
import { useCallback, useEffect, useState } from "react";
import { RefreshCw, Eye, EyeOff, PlugZap } from "lucide-react";
import { usePortalRedirect } from "@/contexts/AuthContext";
import "./Mt5Connections.css";
type Summary = {
  verified: boolean;
  id?: number | string;
  broker?: string;
  maskedLogin?: string;
  server?: string;
  balance?: number | null;
  equity?: number | null;
  connectedLicensedClients?: number;
  connecting?: boolean;
};
const money = (v: number | null | undefined) =>
  v == null
    ? "—"
    : v.toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });
export default function Mt5Connections() {
  usePortalRedirect();
  const [summary, setSummary] = useState<Summary | null>(null),
    [broker, setBroker] = useState(""),
    [login, setLogin] = useState(""),
    [password, setPassword] = useState(""),
    [server, setServer] = useState(""),
    [show, setShow] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try {
      const r = await fetch("/api/admin/mt5/status", {
        credentials: "same-origin",
        cache: "no-store",
      });
      const d = await r.json();
      if (!r.ok) throw Error("Connection could not be verified.");
      setSummary(d);
      if (!d.verified) setError(provisioningMessage(d.connectionCode) ?? "");
      else setError("");
    } catch (e) {
      setSummary((s) => ({ ...s, verified: false }));
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void refresh();
  }, [refresh]);
  useEffect(() => {
    if (!summary?.connecting) return;
    const timer = setInterval(() => void refresh(), 4000);
    return () => clearInterval(timer);
  }, [summary?.connecting, refresh]);
  async function connect(e: React.FormEvent) {
    e.preventDefault();
    if (!Number.isSafeInteger(Number(login)) || Number(login) <= 0) {
      setError("Enter a valid MT5 account number.");
      return;
    }
    setBusy(true);
    setError("");
    const secret = password;
    setPassword("");
    setShow(false);
    try {
      const r = await fetch("/api/admin/mt5/connect", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          broker,
          login,
          password: secret,
          server: server.trim(),
        }),
      });
      const d = await r.json();
      if (!r.ok) throw Error(provisioningMessage(d.code) || "Connection could not be verified. Please check its status before trying again.");
      if (r.status === 202) {setSummary({ verified: false, connecting: ["queued","provisioning"].includes(d.provisioning?.state) });setError(provisioningMessage(d.provisioning?.errorCode)??"");}
      else await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function disconnect() {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/admin/mt5/disconnect", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: summary?.id }),
      });
      if (!r.ok) throw Error("Disconnect could not be confirmed.");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="mentor-mt5">
      <header className="mentor-mt5-heading">
        <h1>Master Account</h1>
      </header>
      {error && <p role="alert">{error}</p>}
      {summary?.verified ? (
        <section
          className="mentor-mt5-card"
          aria-label="Master account summary"
        >
          <h2>Master Account</h2>
          <p className="mentor-mt5-indicator" data-state="verified">
            Connected
          </p>
          <dl className="mentor-master-summary">
            {[
              ["Broker", summary.broker],
              ["Account number", summary.maskedLogin],
              ["Server", summary.server],
              ["Balance", money(summary.balance)],
              ["Equity", money(summary.equity)],
              [
                "Connected licensed clients",
                summary.connectedLicensedClients ?? 0,
              ],
            ].map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <div className="mentor-master-actions">
            <button
              className="mentor-mt5-secondary"
              disabled={busy}
              onClick={() => void refresh()}
            >
              <RefreshCw />
              Refresh
            </button>
            <button
              className="mentor-mt5-secondary"
              disabled={busy}
              onClick={() => void disconnect()}
            >
              Disconnect
            </button>
          </div>
        </section>
      ) : (
        <form onSubmit={connect} className="mentor-mt5-card mentor-mt5-connect">
          <h2>
            <PlugZap />
            Connect Master Account
          </h2>
          <div className="mentor-mt5-fields">
            <label>
              Select Broker
              <select
                required
                value={broker}
                onChange={(e) => setBroker(e.target.value)}
              >
                <option value="">Select Broker</option>
                {supportedMt5Brokers.map(({ id, name }) => (
                  <option key={id} value={id}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              MT5 Account Number
              <input
                required
                inputMode="numeric"
                autoComplete="off"
                value={login}
                onChange={(e) => setLogin(e.target.value)}
              />
            </label>
            <label>
              MT5 Password
              <div className="relative">
                <input
                  required
                  type={show ? "text" : "password"}
                  autoComplete="off"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  className="absolute right-3 top-1/2 -translate-y-1/2"
                  aria-label={show ? "Hide password" : "Show password"}
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff /> : <Eye />}
                </button>
              </div>
            </label>
            <label>
              Broker Server
              <input
                required
                value={server}
                onChange={(e) => setServer(e.target.value)}
              />
            </label>
          </div>
          <button
            className="mentor-mt5-primary"
            disabled={busy || summary?.connecting}
            type="submit"
          >
            {busy || summary?.connecting
              ? "Connecting…"
              : "Connect Master Account"}
          </button>
          {summary?.connecting && (
            <p role="status">Verifying your master account…</p>
          )}
        </form>
      )}
    </div>
  );
}
