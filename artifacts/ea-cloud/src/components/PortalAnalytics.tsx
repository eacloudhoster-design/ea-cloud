import { useEffect, useId, useState, type ReactNode } from "react";
import { useReducedMotion } from "framer-motion";
import { useQuery } from "@tanstack/react-query";
import { Activity, ArrowUpRight, Bot, Cable, ChartColumn, Clock, KeyRound, Users } from "lucide-react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart,
  Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import "./PortalAnalytics.css";

const periods = ["24H", "7D", "30D", "90D", "ALL"] as const;
type Period = typeof periods[number];
type Point = { bucket: string; clients: number; mentors: number; successful: number; failed: number };
type Slice = { name: string; value: number };
type Analytics = {
  asOf: string;
  totals: Record<"clients" | "newClients" | "previousClients" | "mentors" | "approvedMentors" |
    "pendingMentors" | "rejectedMentors" | "pendingAppUsers" | "appUsers" | "licences" | "active" |
    "expired" | "suspended" | "otherLicences" | "connected" | "disconnected" | "enabled" |
    "paused" | "inactive" | "successful" | "failed" | "executed", number> & { capacity: number | null; lots: number | null };
  growth: Point[];
  trades: Point[];
  brokers: Slice[];
  heatmap: { day: number; hour: number; value: number }[];
  events: { type: string; at: string }[];
};

const format = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const tooltipStyle = { background: "#10131b", border: "1px solid #ffffff24", borderRadius: 8, color: "#fff" };
const colors = ["var(--analytics-accent)", "#4ca6bd", "#e4ac61", "#8794ab", "#709f7c"];
const tick = { fill: "#a0a7b6", fontSize: 11 };

function bucketLabel(bucket: string, period: Period) {
  return new Intl.DateTimeFormat(undefined, {
    timeZone: "UTC",
    ...(period === "24H" ? { hour: "2-digit", minute: "2-digit" } as const
      : period === "ALL" ? { month: "short", year: "numeric" } as const
      : { month: "short", day: "numeric" } as const),
  }).format(new Date(bucket + "Z"));
}

function Card({ title, detail, children, wide = false }: {
  title: string; detail: string; children: ReactNode; wide?: boolean;
}) {
  return <section className={`analytics-card ${wide ? "analytics-wide" : ""}`}>
    <h2>{title}</h2><p className="analytics-detail">{detail}</p>{children}
  </section>;
}

function Empty({ children }: { children: ReactNode }) {
  return <p className="analytics-empty">{children}</p>;
}

function Counter({ value }: { value: number | null }) {
  const reduceMotion = useReducedMotion();
  const [displayed, setDisplayed] = useState(value);
  useEffect(() => {
    if (value === null || reduceMotion) {
      setDisplayed(value);
      return;
    }
    let frame = 0;
    const started = performance.now();
    const precision = Number.isInteger(value) ? 1 : 100;
    const animate = (now: number) => {
      const progress = Math.min((now - started) / 400, 1);
      setDisplayed(Math.round(value * (1 - (1 - progress) ** 3) * precision) / precision);
      if (progress < 1) frame = requestAnimationFrame(animate);
    };
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [value, reduceMotion]);
  return <strong className="analytics-value" aria-label={value === null ? "Unavailable" : format.format(value)}>
    {displayed === null ? "—" : format.format(displayed)}
  </strong>;
}

function Metric({ title, value, detail, icon, series, progress }: {
  title: string; value: number | null; detail: string; icon: ReactNode;
  series?: number[]; progress?: number;
}) {
  return <section className="analytics-metric">
    <div className="analytics-metric-label">{icon}<h2>{title}</h2></div>
    <Counter value={value} />
    <p>{detail}</p>
    {series && series.length > 1 && <div className="analytics-spark" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <LineChart data={series.map(value => ({ value }))}><Line dataKey="value" stroke="var(--analytics-accent)" strokeWidth={1.5} dot={false} isAnimationActive={false} /></LineChart>
      </ResponsiveContainer>
    </div>}
    {progress !== undefined && <progress aria-label={title + " share"} max={100} value={progress} />}
  </section>;
}

function Distribution({ values }: { values: Slice[] }) {
  const motion = !useReducedMotion();
  const total = values.reduce((sum, item) => sum + item.value, 0);
  if (!total) return <Empty>No recorded entries</Empty>;
  return <div className="analytics-distribution">
    <div className="analytics-donut">
      <ResponsiveContainer width="100%" height="100%" minWidth={0}>
        <PieChart><Pie isAnimationActive={motion} data={values} dataKey="value" nameKey="name" innerRadius="65%" outerRadius="94%" paddingAngle={3} stroke="none">
          {values.map((item, index) => <Cell key={item.name} fill={colors[index % colors.length]} />)}
        </Pie><Tooltip contentStyle={tooltipStyle} itemStyle={{ color: "#fff" }} /></PieChart>
      </ResponsiveContainer>
      <strong aria-hidden="true">{format.format(total)}</strong>
    </div>
    <ul>{values.map((item, index) => <li key={item.name}><i style={{ background: colors[index % colors.length] }} />{item.name}<strong>{format.format(item.value)}</strong></li>)}</ul>
  </div>;
}

const hours = Array.from({ length: 24 }, (_, hour) => hour);
const weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
function Heatmap({ cells }: { cells: Analytics["heatmap"] }) {
  if (!cells.length) return <Empty>No execution outcomes in the selected period</Empty>;
  const peak = Math.max(...cells.map(cell => cell.value));
  const values = new Map(cells.map(cell => [`${cell.day}:${cell.hour}`, cell.value]));
  return <div className="analytics-heatmap" role="table" aria-label="Execution outcomes by day and hour UTC">
    <div role="row"><span />{hours.map(hour => <span key={hour} role="columnheader">{hour % 6 === 0 ? String(hour).padStart(2, "0") : ""}</span>)}</div>
    {weekdays.map((day, index) => <div role="row" key={day}>
      <span role="rowheader">{day}</span>{hours.map(hour => {
        const value = values.get(`${index + 1}:${hour}`) ?? 0;
        const label = `${day} ${String(hour).padStart(2, "0")}:00 UTC · ${value} outcomes`;
        return <span role="cell" aria-label={label} title={label} key={hour} style={{ backgroundColor: value ? `color-mix(in srgb, var(--analytics-accent) ${20 + value / peak * 80}%, transparent)` : undefined }} />;
      })}
    </div>)}
  </div>;
}

const eventLabels: Record<string, string> = {
  mt5_connection: "MT5 connection recorded", execution_success: "Copy execution succeeded",
  execution_failed: "Copy execution failed", license_created: "Licence issued",
  license_activated: "Licence activated", client_added: "Client added",
  login: "Portal sign-in", profile_updated: "Profile updated",
};

export default function PortalAnalytics({ platform, name }: { platform: boolean; name?: string }) {
  const [period, setPeriod] = useState<Period>("30D");
  const gradient = useId();
  const motion = !useReducedMotion();
  const path = platform ? "/api/superadmin/dashboard/analytics" : "/api/dashboard/analytics";
  const query = useQuery({
    queryKey: [path, period],
    queryFn: async ({ signal }): Promise<Analytics> => {
      const response = await fetch(`${path}?period=${period}`, { signal, cache: "no-store" });
      if (!response.ok) throw new Error("Analytics temporarily unavailable");
      return response.json();
    },
    refetchInterval: 30_000,
    retry: 1,
  });
  const data = query.data;
  const totals = data?.totals;
  const available = totals?.capacity != null ? Math.max(0, totals.capacity - totals.licences) : null;
  const licenses = totals ? [
    { name: "Active", value: totals.active }, { name: "Expired", value: totals.expired },
    { name: "Inactive / suspended", value: totals.suspended }, { name: "Other", value: totals.otherLicences },
    ...(available === null ? [] : [{ name: "Available slots", value: available }]),
  ] : [];
  const growth = data?.growth.map(point => ({ ...point, label: bucketLabel(point.bucket, period) })) ?? [];
  const trades = data?.trades.map(point => ({ ...point, label: bucketLabel(point.bucket, period) })) ?? [];
  const growthPercent = totals && period !== "ALL" && totals.previousClients > 0
    ? (totals.newClients - totals.previousClients) / totals.previousClients * 100 : null;
  return <div className="portal-analytics" data-platform={platform}>
    <header className="analytics-header">
      <div><p className="analytics-scope">{platform ? "Super Admin Portal" : "Mentor Admin Portal"}</p>
        <h1>Dashboard</h1><p>{platform ? "EA Cloud platform analytics" : name ? `Welcome back, ${name}` : "Your trading and client analytics"}</p></div>
      <div className="analytics-filters" role="group" aria-label="Analytics period">
        {periods.map(item => <button type="button" key={item} aria-pressed={period === item} onClick={() => setPeriod(item)}>{item}</button>)}
      </div>
    </header>
    {query.isError && <div className="analytics-notice" role="alert">Analytics temporarily unavailable. <button type="button" onClick={() => void query.refetch()}>Retry</button></div>}
    {!data && query.isPending && <div className="analytics-notice" role="status">Loading dashboard analytics…</div>}
    {data && totals && <>
      <div className="analytics-summary">
        <span><i data-stale={query.isError} /> {query.isError ? "Last available snapshot" : "Data snapshot"} · {new Date(data.asOf).toLocaleString()}</span>
        <span>Period applies to registrations, executions and recent activity</span>
      </div>
      {platform && (totals.pendingAppUsers > 0 || totals.pendingMentors > 0) &&
        <div className="analytics-notice"><Clock size={16} />
          <a href="/superadmin/app-access">{totals.pendingAppUsers} pending app requests</a>
          <a href="/superadmin/mentors">{totals.pendingMentors} pending mentors</a>
        </div>}
      <div className="analytics-metrics">
        {platform && <Metric title="Total mentors" value={totals.mentors} detail={`${totals.approvedMentors} approved · ${totals.rejectedMentors} rejected`} icon={<Users />} />}
        <Metric title="Total clients" value={totals.clients} detail={`${totals.newClients} registrations · ${period}`} icon={<Users />} series={growth.map(p => p.clients)} />
        <Metric title="Active licences" value={totals.active} detail={`${totals.licences} issued overall`} icon={<KeyRound />} progress={totals.licences ? totals.active / totals.licences * 100 : 0} />
        {!platform && <Metric title="Available licences" value={available} detail={totals.capacity === null ? "Licence capacity unavailable" : `${totals.licences} of ${totals.capacity} slots used`} icon={<KeyRound />} />}
        <Metric title="Expired licences" value={totals.expired} detail="Current licence records" icon={<Clock />} />
        <Metric title="Connected MT5" value={totals.connected} detail={`${totals.disconnected} configured, disconnected · stored status`} icon={<Cable />} />
        <Metric title="Copying enabled" value={totals.enabled} detail={`${totals.paused} paused · stored controls`} icon={<Bot />} />
        <Metric title="Trades executed" value={totals.executed} detail={`Successful OPEN and CLOSE records · ${period}`} icon={<ChartColumn />} />
        <Metric title="Successful copy executions" value={totals.successful} detail={`${totals.failed} failed · ${period}`} icon={<ChartColumn />} series={trades.map(p => p.successful)} />
        <Metric title="Recorded opening volume" value={totals.lots} detail={totals.lots === null ? "No recorded lot sizes in this period" : `Lots on successful openings · ${period}`} icon={<Activity />} />
        {platform && <Metric title="Approved app accounts" value={totals.appUsers} detail="Current app access records" icon={<Users />} />}
      </div>
      <div className="analytics-grid">
        <Card title="Trading activity" detail="Recorded copy execution outcomes · UTC" wide>
          {trades.length ? <div className="analytics-chart">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <AreaChart data={trades} margin={{ top: 6, right: 10, left: -18, bottom: 0 }}>
                <defs><linearGradient id={gradient} x1="0" x2="0" y1="0" y2="1"><stop stopColor="var(--analytics-accent)" stopOpacity={.45} /><stop offset="100%" stopColor="var(--analytics-accent)" stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid stroke="#ffffff13" vertical={false} /><XAxis dataKey="label" tick={tick} minTickGap={20} /><YAxis tick={tick} allowDecimals={false} />
                <Tooltip contentStyle={tooltipStyle} /><Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: 11 }} />
                <Area isAnimationActive={motion} type="monotone" dataKey="successful" name="Successful" stroke="var(--analytics-accent)" strokeWidth={2} fill={`url(#${gradient})`} />
                <Area isAnimationActive={motion} type="monotone" dataKey="failed" name="Failed" stroke="#e4ac61" fill="transparent" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div> : <Empty>No execution outcomes in the selected period</Empty>}
        </Card>
        <Card title="Licence distribution" detail={available === null ? "Current issued licences" : "Issued licences and unused allocation"}><Distribution values={licenses} /></Card>
        <Card title={platform ? "Platform growth" : "Client growth"} detail="New registrations by period · UTC" wide>
          {growthPercent !== null && <div className="analytics-growth"><ArrowUpRight size={14} />{growthPercent > 0 ? "+" : ""}{format.format(growthPercent)}% client registrations vs previous period</div>}
          {growth.length ? <div className="analytics-chart">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <LineChart data={growth} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
                <CartesianGrid stroke="#ffffff13" vertical={false} /><XAxis dataKey="label" tick={tick} minTickGap={20} /><YAxis tick={tick} allowDecimals={false} />
                <Tooltip contentStyle={tooltipStyle} /><Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: 11 }} /><Line isAnimationActive={motion} dataKey="clients" name="Clients" type="monotone" stroke="var(--analytics-accent)" strokeWidth={2} />
                {platform && <Line isAnimationActive={motion} dataKey="mentors" name="Mentors" type="monotone" stroke="#4ca6bd" strokeWidth={2} />}
              </LineChart>
            </ResponsiveContainer>
          </div> : <Empty>No registrations in the selected period</Empty>}
        </Card>
        <Card title="Bot controls" detail="Stored settings · live running status unavailable">
          <Distribution values={[{ name: "Enabled", value: totals.enabled }, { name: "Paused", value: totals.paused }, { name: "Inactive", value: totals.inactive }]} />
        </Card>
        <Card title="Execution breakdown" detail="Successful and failed copy outcomes · UTC" wide>
          {trades.length ? <div className="analytics-chart"><ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <BarChart data={trades} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
              <CartesianGrid stroke="#ffffff13" vertical={false} /><XAxis dataKey="label" tick={tick} minTickGap={20} /><YAxis tick={tick} allowDecimals={false} />
              <Tooltip contentStyle={tooltipStyle} /><Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: 11 }} /><Bar isAnimationActive={motion} dataKey="successful" name="Successful" fill="var(--analytics-accent)" radius={[3, 3, 0, 0]} />
              <Bar isAnimationActive={motion} dataKey="failed" name="Failed" fill="#e4ac61" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer></div> : <Empty>No execution outcomes in the selected period</Empty>}
        </Card>
        <Card title="Broker distribution" detail="Top 10 by stored connected client accounts">
          {data.brokers.length ? <div className="analytics-chart"><ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <BarChart data={data.brokers} layout="vertical" margin={{ right: 8 }}>
              <XAxis type="number" tick={tick} allowDecimals={false} /><YAxis type="category" dataKey="name" width={90} tick={tick} />
              <Tooltip contentStyle={tooltipStyle} /><Bar isAnimationActive={motion} dataKey="value" name="Connected" fill="var(--analytics-accent)" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer></div> : <Empty>No stored connected accounts</Empty>}
        </Card>
        <Card title="Trading heatmap" detail="Execution outcomes by weekday and hour · UTC" wide><Heatmap cells={data.heatmap} /></Card>
        <Card title="Recent monitoring" detail="Recorded events · refreshes every 30 seconds">
          {data.events.length ? <ul className="analytics-events">{data.events.map((event, index) =>
            <li key={`${event.at}-${index}`}><i data-failed={event.type === "execution_failed"} /><span>{eventLabels[event.type] ?? event.type.replaceAll("_", " ")}</span><time dateTime={event.at}>{new Date(event.at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}</time></li>
          )}</ul> : <Empty>No recorded activity in the selected period</Empty>}
        </Card>
        <Card title="Trading performance and equity" detail="Profit/loss, historical balances, account equity and open positions" wide>
          <Empty>Verified account history and live position totals are unavailable for this dashboard.</Empty>
        </Card>
        {platform && <Card title="Platform services" detail="Current analytics availability">
          <p className="analytics-service"><i data-stale={query.isError} />{query.isError ? "Analytics unavailable" : "Portal API and database responding"}</p>
          <p className="analytics-detail">Verified subscription revenue, active subscription totals and trade-engine availability are unavailable.</p>
        </Card>}
      </div>
    </>}
  </div>;
}
