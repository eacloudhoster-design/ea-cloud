import { useId, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useReducedMotion } from "framer-motion";
import { Activity, ArrowDownRight, ArrowUpRight, Bot, Cable, Clock, KeyRound, Users } from "lucide-react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAuth, usePortalRedirect } from "@/contexts/AuthContext";
import "./MentorDashboard.css";

const periods = ["7D", "30D", "90D"] as const;
type Period = typeof periods[number];
type Snapshot = {
  asOf: string;
  totals: {
    capacity: number | null; active: number; licences: number; connected: number; disconnected: number;
    enabled: number; paused: number; inactive: number; clients: number; previousClients: number; newClients: number;
    successful: number; failed: number;
  };
  growth: { bucket: string; clients: number }[];
  trades: { bucket: string; successful: number; failed: number }[];
  brokers: { name: string; value: number }[];
  events: { type: string; at: string }[];
};

const number = new Intl.NumberFormat();
const date = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", timeZone: "UTC" });
const eventDate = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
const statusColors = ["#35b779", "#efa642", "#dc002b"];
const chartTooltip = { background: "#100608", border: "1px solid #56202a", borderRadius: 8, color: "white" };
const chartTick = { fontSize: 11, fill: "#b9b1b3" };
const eventNames: Record<string, string> = {
  mt5_connection: "MT5 account connected", execution_success: "Copy execution succeeded",
  execution_failed: "Copy execution failed", license_created: "Licence issued",
  license_activated: "Licence activated", client_added: "Client registered",
  login: "Portal sign-in", profile_updated: "Profile updated",
};

function Sparkline({ values }: { values: number[] }) {
  const id = useId();
  if (values.length < 2) return null;
  return <div className="mentor-sparkline" aria-hidden="true">
    <ResponsiveContainer width="100%" height="100%" minWidth={0}>
      <AreaChart data={values.map(value => ({ value }))}>
        <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop stopColor="#dc002b" stopOpacity={.35} /><stop offset="100%" stopColor="#dc002b" stopOpacity={0} /></linearGradient></defs>
        <Area type="monotone" dataKey="value" stroke="#ec3155" strokeWidth={1.4} fill={`url(#${id})`} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  </div>;
}

export default function AdminDashboard() {
  usePortalRedirect();
  const { user } = useAuth();
  const [period, setPeriod] = useState<Period>("7D");
  const [status, setStatus] = useState<"accounts" | "bots">("accounts");
  const id = useId();
  const motion = !useReducedMotion();
  const query = useQuery({
    queryKey: ["mentor-dashboard-analytics", user?.id, period],
    enabled: !!user,
    queryFn: async ({ signal }): Promise<Snapshot> => {
      const response = await fetch(`/api/dashboard/analytics?period=${period}`, { cache: "no-store", signal });
      if (!response.ok) throw new Error("Analytics unavailable");
      return response.json();
    },
    refetchInterval: 30_000,
    retry: 1,
  });
  const data = query.data;
  const totals = data?.totals;
  const chart = data?.trades.map(point => ({
    ...point,
    label: date.format(new Date(point.bucket + "Z")),
  })) ?? [];
  const activity = chart.map(point => point.successful + point.failed);
  const growth = totals && totals.previousClients > 0
    ? Math.round((totals.newClients - totals.previousClients) / totals.previousClients * 100) : null;
  const metrics = [
    { title: "Maximum licences", icon: KeyRound, value: totals?.capacity, detail: totals ? `${number.format(totals.licences)} issued` : undefined },
    { title: "Active licences", icon: KeyRound, value: totals?.active, detail: "Current licence records" },
    { title: "Connected accounts", icon: Cable, value: totals?.connected, detail: "Stored MT5 status" },
    { title: "Running bots", icon: Bot, value: null, detail: totals ? `${number.format(totals.enabled)} enabled · live unavailable` : "Live status unavailable" },
    { title: "Total clients", icon: Users, value: totals?.clients, detail: totals ? `${number.format(totals.newClients)} new · ${period}` : undefined, spark: data?.growth.map(point => point.clients), growth },
    { title: "Trading activity", icon: Activity, value: totals ? totals.successful + totals.failed : undefined, detail: `Copy outcomes · ${period}`, spark: activity },
  ];
  const slices = totals ? (status === "accounts"
    ? [{ name: "Connected", value: totals.connected, color: statusColors[0] }, { name: "Disconnected", value: totals.disconnected, color: statusColors[2] }]
    : [{ name: "Enabled", value: totals.enabled, color: statusColors[0] }, { name: "Paused", value: totals.paused, color: statusColors[1] }, { name: "Inactive", value: totals.inactive, color: statusColors[2] }]) : [];
  const statusTotal = slices.reduce((sum, slice) => sum + slice.value, 0);

  return <div className="mentor-dashboard">
    <header className="mentor-dashboard-header">
      <div><h1>{user?.firstName ? `Welcome back, ${user.firstName}` : "Dashboard"}</h1>
        <p>Monitor your clients, licences and trading activity.</p></div>
      {data && <span className="mentor-snapshot" data-stale={query.isError}><Clock size={14} />{query.isError ? "Last available snapshot" : "Updated"} · {eventDate.format(new Date(data.asOf))}</span>}
    </header>
    {query.isPending && <p role="status" className="mentor-dashboard-notice">Loading dashboard analytics…</p>}
    {query.isError && <p role="alert" className="mentor-dashboard-notice">Analytics temporarily unavailable. <button type="button" onClick={() => void query.refetch()}>Retry</button></p>}
    <div className="mentor-metrics">
      {metrics.map(({ title, value, detail, icon: Icon, spark, growth }) =>
        <section className="mentor-panel mentor-metric" key={title}>
          <h2>{title}</h2><Icon className="mentor-metric-icon" aria-hidden="true" />
          <strong>{value == null ? "—" : number.format(value)}</strong>
          <p>{detail}</p>
          {growth != null && growth !== 0 && <span className="mentor-comparison" data-down={growth < 0} aria-label={`${growth}% vs previous period`}>
            {growth > 0 ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
            {growth > 0 ? "+" : ""}{growth}% <small>vs prior {period}</small>
          </span>}
          {spark && <Sparkline values={spark} />}
        </section>)}
    </div>
    <div className="mentor-dashboard-grid">
      <section className="mentor-panel mentor-recent">
        <div className="mentor-panel-heading"><div><h2>Recent activity</h2><p>Recorded events · {period}</p></div></div>
        {data?.events.length ? <ul className="mentor-event-list">
          {data.events.map((event, index) => <li key={`${event.at}-${index}`}>
            <span className="mentor-event-marker" data-failed={event.type === "execution_failed"}><Activity size={13} /></span>
            <span>{eventNames[event.type] ?? event.type.replaceAll("_", " ")}</span>
            <time dateTime={event.at}>{eventDate.format(new Date(event.at))}</time>
          </li>)}
        </ul> : <p className="mentor-chart-empty">{data ? "No recorded activity in this period" : "Activity unavailable"}</p>}
      </section>
      <section className="mentor-panel mentor-trading">
        <div className="mentor-panel-heading">
          <div><h2>Trading activity</h2><p>Recorded copy outcomes · UTC</p></div>
          <div className="mentor-segment" role="group" aria-label="Trading activity period">
            {periods.map(item => <button key={item} type="button" aria-pressed={period === item} onClick={() => setPeriod(item)}>{item}</button>)}
          </div>
        </div>
        {chart.length ? <div className="mentor-bars">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <BarChart data={chart} margin={{ top: 8, right: 5, left: -19, bottom: 0 }}>
              <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop stopColor="#f11043" /><stop offset="100%" stopColor="#800018" /></linearGradient></defs>
              <CartesianGrid vertical={false} stroke="#3b151d" strokeDasharray="3 4" />
              <XAxis dataKey="label" tick={chartTick} minTickGap={14} axisLine={false} tickLine={false} />
              <YAxis tick={chartTick} allowDecimals={false} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={chartTooltip} itemStyle={{ color: "#fff" }} cursor={{ fill: "#ffffff09" }} />
              <Bar dataKey="successful" stackId="outcomes" name="Successful" fill={`url(#${id})`} maxBarSize={35} isAnimationActive={motion} />
              <Bar dataKey="failed" stackId="outcomes" name="Failed" fill="#efa642" radius={[3, 3, 0, 0]} maxBarSize={35} isAnimationActive={motion} />
            </BarChart>
          </ResponsiveContainer>
        </div> : <p className="mentor-chart-empty">{data ? "No copy outcomes in this period" : "Trading data unavailable"}</p>}
        {chart.length > 0 && <p className="mentor-chart-key"><span><i />Successful</span><span><i />Failed</span></p>}
      </section>
      <section className="mentor-panel mentor-brokers">
        <div className="mentor-panel-heading"><div><h2>Broker distribution</h2><p>Share of stored connected accounts · top 10</p></div></div>
        {data?.brokers.length ? <div className="mentor-table-scroll"><table>
          <thead><tr><th scope="col">Broker</th><th scope="col">Accounts</th><th scope="col">Share</th></tr></thead>
          <tbody>{data.brokers.map(broker => {
            const share = totals?.connected ? Math.round(broker.value / totals.connected * 100) : 0;
            return <tr key={broker.name}><td>{broker.name}</td><td>{number.format(broker.value)}</td>
              <td><span>{share}%</span><progress aria-label={`${broker.name} share`} value={share} max={100} /></td></tr>;
          })}</tbody></table></div> : <p className="mentor-chart-empty">{data ? "No stored connected accounts" : "Broker data unavailable"}</p>}
      </section>
      <section className="mentor-panel mentor-status">
        <div className="mentor-panel-heading">
          <div><h2>Account and bot status</h2><p>{status === "accounts" ? "Stored connection records" : "Stored controls · live status unavailable"}</p></div>
          <div className="mentor-segment" role="group" aria-label="Status chart">
            <button type="button" aria-pressed={status === "accounts"} onClick={() => setStatus("accounts")}>MT5</button>
            <button type="button" aria-pressed={status === "bots"} onClick={() => setStatus("bots")}>Bots</button>
          </div>
        </div>
        {statusTotal ? <div className="mentor-status-body">
          <div className="mentor-donut">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <PieChart><Pie data={slices} dataKey="value" nameKey="name" innerRadius="65%" outerRadius="93%" paddingAngle={2} stroke="none" isAnimationActive={motion}>
                {slices.map(slice => <Cell key={slice.name} fill={slice.color} />)}
              </Pie><Tooltip contentStyle={chartTooltip} itemStyle={{ color: "#fff" }} /></PieChart>
            </ResponsiveContainer><strong aria-hidden="true">{number.format(statusTotal)}</strong>
          </div>
          <ul>{slices.map(slice => <li key={slice.name}><i style={{ background: slice.color }} /><span>{slice.name}</span><strong>{number.format(slice.value)}</strong></li>)}</ul>
        </div> : <p className="mentor-chart-empty">{data ? "No recorded status entries" : "Status unavailable"}</p>}
      </section>
    </div>
  </div>;
}
