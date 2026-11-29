import { useState } from "react";
import { brokers } from "@/lib/brokers";
import "./ConnectedAccountCard.css";

const cloudLogo = `${import.meta.env.BASE_URL}ea-cloud-logo.jpeg`;

interface Props {
  login: string;
  server: string;
  broker?: string | null;
  artwork: string;
  balance?: number | null;
  profit?: number | null;
  leverage?: number | null;
  currency?: string | null;
}

function money(value: number | null | undefined, currency: string | null | undefined, showSign = false) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "Unavailable";
  const amount = new Intl.NumberFormat(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(value));
  const sign = value < 0 ? "−" : showSign && value > 0 ? "+" : "";
  return `${sign}${currency ? `${currency} ` : ""}${amount}`;
}

export default function ConnectedAccountCard({ login, server, broker, artwork, balance, profit, leverage, currency }: Props) {
  const [flipped, setFlipped] = useState(false);
  const [failedArtwork, setFailedArtwork] = useState("");
  const masked = `**** ${login.slice(-3)}`;
  const brokerName = brokers.find(item => item.id === broker)?.name ?? broker ?? "Broker unavailable";

  return (
    <div className="mt5-account-card" data-flipped={flipped}>
      <div className="mt5-account-card-turn">
        <div className="mt5-account-face mt5-account-front" aria-hidden={flipped}>
          <div className="mt5-card-brand">
            <img src={cloudLogo} alt="" />
            <span>EA CLOUD</span>
          </div>
          {artwork && failedArtwork !== artwork && (
            <img className="mt5-card-artwork" src={artwork} alt="" onError={() => setFailedArtwork(artwork)} />
          )}
          <div className="mt5-card-identity">
            <span className="mt5-card-label">MT5 Account</span>
            <strong>{masked}</strong>
          </div>
          <span className="mt5-card-hint">Tap to flip</span>
        </div>
        <div className="mt5-account-face mt5-account-back" aria-hidden={!flipped}>
          <div className="mt5-card-back-heading">
            <img src={cloudLogo} alt="EA Cloud" />
            <div><strong>{brokerName}</strong><span>{server}</span></div>
            <b>MT5</b>
          </div>
          <strong className="mt5-card-back-number">{masked}</strong>
          <dl className="mt5-card-financials">
            <div><dt>Balance</dt><dd>{money(balance, currency)}</dd></div>
            <div><dt>Leverage</dt><dd>{typeof leverage === "number" && Number.isSafeInteger(leverage) && leverage > 0 ? `1:${leverage}` : "Unavailable"}</dd></div>
            <div><dt>Profit &amp; loss</dt><dd data-profit={typeof profit === "number" && profit !== 0 ? profit > 0 ? "gain" : "loss" : undefined}>{money(profit, currency, true)}</dd></div>
            <div><dt>Currency</dt><dd>{currency || "Unavailable"}</dd></div>
          </dl>
          <span className="mt5-card-hint">Tap to flip back</span>
        </div>
      </div>
      <button
        type="button"
        className="mt5-card-flip"
        aria-label={flipped ? "Flip back to MT5 account card front" : "Flip MT5 account card to show account metrics"}
        onClick={() => setFlipped(value => !value)}
      />
    </div>
  );
}
