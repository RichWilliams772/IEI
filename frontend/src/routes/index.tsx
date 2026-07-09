import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import {
  Activity, AlertTriangle, Brain, Cpu, Gauge, Sparkles, Thermometer,
  Waves, Zap, ShieldCheck, TrendingUp, TrendingDown, CircleDot,
  Factory, Wind, Sun, Battery, ArrowRight,
} from "lucide-react";
import {
  AreaChart, Area, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  RadialBarChart, RadialBar, PolarAngleAxis,
} from "recharts";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "IEI — Intelligent Energy Intelligence Dashboard" },
      {
        name: "description",
        content:
          "AI-powered enterprise energy monitoring: real-time telemetry, equipment health, anomaly detection, and predictive insights.",
      },
    ],
  }),
  component: Dashboard,
});

const seedSeries = Array.from({ length: 24 }, (_, i) => ({
  t: `${String(i).padStart(2, "0")}:00`,
  power: 280 + Math.sin(i / 2) * 60 + Math.random() * 40,
  load: 220 + Math.cos(i / 3) * 50 + Math.random() * 30,
  forecast: 290 + Math.sin(i / 2 + 0.5) * 55,
}));

/*_____________________________Dashboard_______________________________*/
function Dashboard() {
  // Login state
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  // Dashboard state
  const [series, setSeries] = useState(seedSeries);
  const [now, setNow] = useState(new Date());

  const [dashboard, setDashboard] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);

  const [activePage, setActivePage] = useState("Overview");

  // Restore login after page loads
  useEffect(() => {
    if (typeof window !== "undefined") {
      setIsLoggedIn(localStorage.getItem("iei_auth") === "true");
    }
  }, []);

  // Keeps the system clock and fallback demo chart moving
  useEffect(() => {
    const id = setInterval(() => {
      setNow(new Date());

      setSeries((prev) => {
        const next = prev.slice(1);
        const last = prev[prev.length - 1];

        next.push({
          t: last.t,
          power: Math.max(
            150,
            Math.min(420, last.power + (Math.random() - 0.5) * 30)
          ),
          load: Math.max(
            120,
            Math.min(360, last.load + (Math.random() - 0.5) * 25)
          ),
          forecast: last.forecast + (Math.random() - 0.5) * 10,
        });

        return next;
      });
    }, 2000);

    return () => clearInterval(id);
  }, []);

  // Pulls real data from your FastAPI backend
  useEffect(() => {
    const fetchBackendData = async () => {
      try {
        const dashboardResponse = await fetch(
          "http://127.0.0.1:8002/dashboard"
        );

        const historyResponse = await fetch(
          "http://127.0.0.1:8002/history"
        );

        const dashboardData = await dashboardResponse.json();
        const historyData = await historyResponse.json();

        setDashboard(dashboardData);
        setHistory(historyData);
      } catch (error) {
        console.error("Error connecting to FastAPI backend:", error);
      }
    };

    fetchBackendData();

    const interval = setInterval(fetchBackendData, 5000);

    return () => clearInterval(interval);
  }, []);

  
    // Show login screen until authenticated
  if (!isLoggedIn) {
    return <LoginScreen onLogin={() => setIsLoggedIn(true)} />;
  }

  return (
    <div className="min-h-screen bg-obsidian text-slate-200 font-sans">
      <div className="fixed inset-0 pointer-events-none -z-10">
        <div className="absolute -top-40 -left-40 size-[520px] rounded-full bg-neon/15 blur-3xl" />
        <div className="absolute top-40 -right-40 size-[520px] rounded-full bg-energy/10 blur-3xl" />
        <div className="absolute bottom-0 left-1/3 size-[420px] rounded-full bg-warning/10 blur-3xl" />
      </div>

      <Header
        now={now}
        activePage={activePage}
        setActivePage={setActivePage}
        onLogout={() => {
          localStorage.removeItem("iei_auth");
          setIsLoggedIn(false);
        }}
      />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {activePage === "Overview" && (
          <>
            <KPIs dashboard={dashboard} />

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <TelemetryCard
                data={history.length > 0 ? history : series}
              />
              <AlertsCard dashboard={dashboard} />
              <ComponentsCard dashboard={dashboard} />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <InsightsCard dashboard={dashboard} />
              <PredictionCard dashboard={dashboard} />
              <FlowCard dashboard={dashboard} />
              <HealthGauge dashboard={dashboard} />
            </div>
          </>
        )}

        {activePage === "Telemetry" && (
          <TelemetryCard
            data={history.length > 0 ? history : series}
          />
        )}

        {activePage === "Equipment" && (
          <ComponentsCard dashboard={dashboard} />
        )}

        {activePage === "Alerts" && (
          <AlertsCard dashboard={dashboard} />
        )}

        {activePage === "Reports" && (
          <Glass className="p-6">
            <h2 className="text-xl font-bold text-white">
              Reports
            </h2>

            <p className="text-sm text-slate-400 mt-2">
              AI-generated system reports will appear here.
            </p>
          </Glass>
        )}
      </main>
    </div>
  );
}





  
/* ───────────────────────── Login Screen ───────────────────────── */

function LoginScreen({
  onLogin,
}: {
  onLogin: () => void;
}) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const handleLogin = (e: React.FormEvent) => {
    e.preventDefault();

    if (username === "admin" && password === "iei2026") {
      localStorage.setItem("iei_auth", "true");
      onLogin();
    } else {
      setError("Invalid username or password");
    }
  };

  return (
    <div className="min-h-screen bg-obsidian text-slate-200 flex items-center justify-center">
      <Glass className="w-full max-w-md p-8">

        <div className="flex flex-col items-center mb-8">
          <div className="size-14 rounded-2xl bg-gradient-to-br from-neon to-energy grid place-items-center mb-4">
            <Zap className="size-7 text-obsidian" strokeWidth={3} />
          </div>

          <h1 className="font-display text-3xl font-bold text-white">
            IEI
          </h1>

          <p className="text-sm text-slate-400 mt-2">
            Intelligent Energy Infrastructure
          </p>
        </div>

        <form onSubmit={handleLogin} className="space-y-4">

          <input
            type="text"
            placeholder="Username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className="w-full rounded-xl bg-white/5 border border-white/10 px-4 py-3 text-white outline-none"
          />

          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-xl bg-white/5 border border-white/10 px-4 py-3 text-white outline-none"
          />

          {error && (
            <div className="text-warning text-sm">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="w-full rounded-xl bg-energy text-obsidian font-bold py-3 hover:opacity-90 transition"
          >
            Sign In
          </button>

        </form>

        <div className="mt-6 text-center text-xs text-slate-500">
          Demo Login
          <br />
          Username: <b>admin</b>
          <br />
          Password: <b>iei2026</b>
        </div>

      </Glass>
    </div>
  );
}

/* ───────────────────────── Header ───────────────────────── */

function Header({
  now,
  activePage,
  setActivePage,
  onLogout,
}: {
  now: Date;
  activePage: string;
  setActivePage: (page: string) => void;
  onLogout: () => void;
}) {
  return (
    <header className="sticky top-0 z-40 border-b border-white/5 backdrop-blur-xl bg-obsidian/60">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">

        {/* Logo */}
        <div className="flex items-center gap-3 min-w-0">
          <div className="relative size-9 rounded-xl bg-gradient-to-br from-neon to-energy grid place-items-center shadow-[0_0_24px_rgba(59,130,246,0.45)]">
            <Zap className="size-4 text-obsidian" strokeWidth={3} />
          </div>

          <div className="min-w-0">
            <div className="font-display font-bold text-white text-lg tracking-tight leading-none">
              IEI
            </div>

            <div className="text-[10px] uppercase tracking-[0.2em] text-slate-400 leading-none mt-1">
              Intelligent Energy
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="hidden md:flex items-center gap-1 text-sm">
  {["Overview", "Telemetry", "Equipment", "Alerts", "Reports"].map((page) => (
    <button
      key={page}
      onClick={() => setActivePage(page)}
      className={`px-3 py-1.5 rounded-lg transition-colors ${
        activePage === page
          ? "bg-white/5 text-white"
          : "text-slate-400 hover:text-white"
      }`}
    >
      {page}
    </button>
  ))}
</nav>
        

        {/* Right Side */}
        <div className="flex items-center gap-3">
          <StatusBadge />

          <button
            onClick={onLogout}
            className="hidden sm:inline-flex items-center px-3 py-2 rounded-lg
                       bg-white/5 border border-white/10
                       text-xs font-bold text-slate-300
                       hover:bg-warning/10
                       hover:border-warning/30
                       hover:text-white
                       transition"
          >
            Logout
          </button>

          <div className="hidden sm:flex flex-col items-end text-right">
            <div className="text-[10px] uppercase tracking-widest text-slate-500">
              System Time
            </div>

            <div className="text-xs font-mono text-slate-300">
              {now.toLocaleTimeString()}
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}
/*______________________StatusBadge____________________*/
function StatusBadge() {
  return (
    <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-energy/10 border border-energy/30">
      <span className="relative flex size-2">
        <span className="absolute inline-flex h-full w-full rounded-full bg-energy opacity-75 animate-ping" />
        <span className="relative inline-flex size-2 rounded-full bg-energy" />
      </span>

      <span className="text-[10px] font-bold uppercase tracking-widest text-energy">
        All Systems Nominal
      </span>
    </div>
  );
}
/* ───────────────────────── Glass shell ───────────────────────── */

function Glass({ className = "", children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={`relative rounded-2xl border border-white/10 bg-white/[0.03] backdrop-blur-xl shadow-[0_8px_32px_-12px_rgba(0,0,0,0.5)] ${className}`}>
      <div className="absolute inset-x-6 -top-px h-px bg-gradient-to-r from-transparent via-white/20 to-transparent" />
      {children}
    </div>
  );
}
/* ───────────────────────── KPIs ───────────────────────── */
function KPIs({ dashboard }: { dashboard: any }) {
  const percent = (value: number, max: number) =>
    Math.min(Math.max((value / max) * 100, 0), 100);

  const voltage = Number(dashboard?.voltage ?? 0);
  const current = Number(dashboard?.current ?? 0);
  const frequency = Number(dashboard?.frequency ?? 0);
  const activePower = Number(dashboard?.active_power ?? 0);

  const kpis = [
    {
      label: "Voltage",
      value: voltage || "--",
      unit: "V",
      delta: voltage >= 470 && voltage <= 490 ? "Nominal" : "Check",
      trend: voltage >= 470 && voltage <= 490 ? "flat" : "up",
      icon: Zap,
      color: "warning" as const,
      bar: percent(voltage, 600),
    },
    {
      label: "Current",
      value: current || "--",
      unit: "A",
      delta: current < 750 ? "Normal" : "High",
      trend: current < 750 ? "flat" : "up",
      icon: Gauge,
      color: "neon" as const,
      bar: percent(current, 1000),
    },
    {
      label: "Frequency",
      value: frequency || "--",
      unit: "Hz",
      delta: frequency >= 59.8 && frequency <= 60.2 ? "Stable" : "Drift",
      trend: frequency >= 59.8 && frequency <= 60.2 ? "flat" : "down",
      icon: Waves,
      color: "energy" as const,
      bar: percent(frequency, 70),
    },
    {
      label: "Active Power",
      value: activePower || "--",
      unit: "kW",
      delta: activePower < 350 ? "Normal" : "High Load",
      trend: activePower < 350 ? "flat" : "up",
      icon: Zap,
      color: "energy" as const,
      bar: percent(activePower, 500),
    },
  ];

  const colorStyles = {
    warning: {
      bg: "bg-warning/10",
      text: "text-warning",
      border: "border-warning/20",
      bar: "bg-warning",
    },
    neon: {
      bg: "bg-neon/10",
      text: "text-neon",
      border: "border-neon/20",
      bar: "bg-neon",
    },
    energy: {
      bg: "bg-energy/10",
      text: "text-energy",
      border: "border-energy/20",
      bar: "bg-energy",
    },
  };

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {kpis.map((k) => (
        <Glass key={k.label} className="p-5">
          <div className="flex items-start justify-between mb-4">
            <div
              className={`size-10 rounded-xl grid place-items-center border
              ${colorStyles[k.color].bg}
              ${colorStyles[k.color].text}
              ${colorStyles[k.color].border}`}
            >
              <k.icon className="size-5" />
            </div>

            <div
              className={`flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider ${
                k.trend === "up"
                  ? "text-energy"
                  : k.trend === "down"
                  ? "text-warning"
                  : "text-slate-400"
              }`}
            >
              {k.trend === "up" && <TrendingUp className="size-3" />}
              {k.trend === "down" && <TrendingDown className="size-3" />}
              {k.trend === "flat" && <CircleDot className="size-3" />}
              {k.delta}
            </div>
          </div>

          <div className="text-[10px] uppercase tracking-[0.18em] text-slate-400 font-bold">
            {k.label}
          </div>

          <div className="mt-1 flex items-baseline gap-1.5">
            <div className="font-display text-3xl font-bold text-white tabular-nums">
              {k.value}
            </div>

            <div className="text-sm text-slate-500">{k.unit}</div>
          </div>

          <div className="mt-4 h-1 rounded-full bg-white/5 overflow-hidden">
            <div
              className={`h-full ${colorStyles[k.color].bar}`}
              style={{ width: `${k.bar}%` }}
            />
          </div>
        </Glass>
      ))}
    </div>
  );
}

/* ───────────────────────── Telemetry ───────────────────────── */
function TelemetryCard({ data }: { data: any[] }) {
  const chartData = data.map((item) => ({
    t: item.timestamp
      ? new Date(item.timestamp).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })
      : item.t,
    active_power: Number(item.active_power ?? item.power ?? 0),
    reactive_power: Number(item.reactive_power ?? item.load ?? 0),
    forecast_power: null,
  }));

  const lastPoint = chartData[chartData.length - 1];

  const forecastData = lastPoint
    ? [
        {
          ...lastPoint,
          forecast_power: lastPoint.active_power,
        },
        ...Array.from({ length: 5 }, (_, i) => ({
          t: `+${i + 1}`,
          active_power: null,
          reactive_power: null,
          forecast_power: Number(lastPoint.active_power) + (i + 1) * 5,
        })),
      ]
    : [];

  const combinedData = [...chartData, ...forecastData];

  return (
    <Glass className="p-5">
  <div className="mb-4">
    <h3 className="text-lg font-semibold text-white">
      Real-Time Telemetry
    </h3>

    <p className="text-sm text-slate-400">
      Active, reactive, and AI forecasted power trends
    </p>
  </div>

  <ResponsiveContainer width="100%" height={260}>
    <AreaChart data={combinedData}>
      <CartesianGrid
        stroke="#334155"
        strokeDasharray="3 3"
        opacity={0.25}
      />

      <XAxis
        dataKey="t"
        axisLine={false}
        tickLine={false}
      />

      <YAxis
        axisLine={false}
        tickLine={false}
      />

      <Tooltip
        contentStyle={{
          background: "#111827",
          border: "1px solid #334155",
          borderRadius: "10px",
        }}
      />

      <Area
        type="natural"
        dataKey="active_power"
        name="Active Power"
        stroke="#22c55e"
        fill="#22c55e"
        fillOpacity={0.18}
        connectNulls={false}
      />

      <Area
        type="natural"
        dataKey="reactive_power"
        name="Reactive Power"
        stroke="#3b82f6"
        fill="#3b82f6"
        fillOpacity={0.10}
        connectNulls={false}
      />

      <Line
        type="natural"
        dataKey="forecast_power"
        name="AI Forecast"
        stroke="#f59e0b"
        strokeWidth={3}
        strokeDasharray="8 4"
        dot={false}
        connectNulls={false}
      />
    </AreaChart>
  </ResponsiveContainer>
</Glass>
  );
}
/* ───────────────────────── Component Details ───────────────────────── */
function ComponentsCard({ dashboard }: { dashboard: any }) {
  const components = dashboard?.components ?? {};
  const componentEntries = Object.entries(components);

  const [selectedKey, setSelectedKey] = useState("");

  useEffect(() => {
    if (componentEntries.length && !selectedKey) {
      setSelectedKey(componentEntries[0][0]);
    }
  }, [componentEntries, selectedKey]);

  const selectedComponent: any = components[selectedKey];

  return (
    <Glass className="p-5">
      <div className="flex items-center gap-3 mb-4">
        <div className="size-9 rounded-lg bg-energy/10 border border-energy/20 grid place-items-center text-energy">
          <Cpu className="size-4" />
        </div>

        <div>
          <h2 className="font-display font-bold text-white">
            Component Details
          </h2>
          <p className="text-xs text-slate-400">
            Select an electrical asset
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="space-y-2 max-h-[320px] overflow-y-auto pr-1">
          {componentEntries.map(([key, component]: any) => (
            <button
              key={key}
              onClick={() => setSelectedKey(key)}
              className={`w-full text-left p-3 rounded-xl border transition ${
                selectedKey === key
                  ? "bg-energy/10 border-energy/30"
                  : "bg-white/[0.02] border-white/5 hover:bg-white/[0.05]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-white">
                    {component.name ?? key}
                  </div>
                  <div className="text-[10px] uppercase tracking-widest text-slate-500">
                    {component.type ?? "Component"}
                  </div>
                </div>

                <div
                  className={`text-[10px] font-bold uppercase ${
                    component.energized ? "text-energy" : "text-warning"
                  }`}
                >
                  {component.energized ? "On" : "Off"}
                </div>
              </div>
            </button>
          ))}
        </div>

        {selectedComponent ? (
          <div className="rounded-xl bg-white/[0.02] border border-white/5 p-4">
            <div className="mb-4">
              <div className="text-base font-bold text-white">
                {selectedComponent.name ?? selectedKey}
              </div>
              <div className="text-[10px] uppercase tracking-widest text-slate-500">
                {selectedComponent.type ?? "Component"}
              </div>
            </div>

            <DetailRow
              label="Status"
              value={selectedComponent.energized ? "Energized" : "Offline"}
            />

            <DetailRow
              label="Voltage"
              value={`${selectedComponent.voltage ?? 0} V`}
            />

            {Number(selectedComponent.current ?? 0) > 0 && (
              <DetailRow
                label="Current"
                value={`${Number(selectedComponent.current).toFixed(2)} A`}
              />
            )}

            {Number(selectedComponent.real_power ?? 0) > 0 && (
              <DetailRow
                label="Real Power"
                value={`${Number(selectedComponent.real_power).toFixed(2)} kW`}
              />
            )}

            {Number(selectedComponent.reactive_power ?? 0) > 0 && (
              <DetailRow
                label="Reactive Power"
                value={`${Number(selectedComponent.reactive_power).toFixed(2)} kVAR`}
              />
            )}

            <DetailRow
              label="Frequency"
              value={`${selectedComponent.frequency ?? 0} Hz`}
            />

            {selectedComponent.power_factor != null && (
              <DetailRow
                label="Power Factor"
                value={Number(selectedComponent.power_factor).toFixed(2)}
              />
            )}
          </div>
        ) : (
          <div className="text-sm text-slate-400">No component selected.</div>
        )}
      </div>
    </Glass>
  );
}

/* ───────────────────────── Detail Row ───────────────────────── */

function DetailRow({
  label,
  value,
}: {
  label: string;
  value: any;
}) {
  return (
    <div className="flex justify-between items-center px-3 py-3 text-sm">
      <span className="text-slate-400">{label}</span>
      <span className="font-medium text-white">{value}</span>
    </div>
  );
}

/* ───────────────────────── Alerts ───────────────────────── */
function AlertsCard({ dashboard }: { dashboard: any }) {
  const backendAlerts = dashboard?.alerts ?? [];

  const alertTitles: Record<string, string> = {
    "High temperature detected": "High Temperature",
    "High pressure detected": "Pressure Spike",
    "Equipment health warning": "Equipment Health Warning",
    "Frequency instability detected": "Frequency Instability",
  };

  return (
    <Glass className="p-5">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="size-9 rounded-lg bg-warning/10 border border-warning/20 grid place-items-center text-warning">
            <AlertTriangle className="size-4" />
          </div>

          <div>
            <h2 className="font-display font-bold text-white">
              Active Alerts
            </h2>

            <p className="text-xs text-slate-400">
              {backendAlerts.length} requiring attention
            </p>
          </div>
        </div>

        <span className="px-2 py-0.5 rounded-full bg-warning/15 text-warning text-[10px] font-bold uppercase tracking-wider">
          Live
        </span>
      </div>

      {backendAlerts.length === 0 ? (
        <div className="p-4 rounded-xl bg-energy/10 border border-energy/20">
          <div className="text-sm font-semibold text-white">
            No Active Alerts
          </div>

          <div className="text-xs text-slate-400 mt-1">
            System operating normally
          </div>
        </div>
      ) : (
        <ul className="space-y-3">
          {backendAlerts.map((alert: string, index: number) => (
            <li
              key={index}
              className="group p-3 rounded-xl bg-white/[0.02] border border-warning/20 hover:border-warning/40 transition-colors"
            >
              <div className="flex items-start gap-3">
                <div className="mt-0.5 size-2 rounded-full bg-warning shrink-0" />

                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-sm font-semibold text-white truncate">
                      {alertTitles[alert] ?? "System Alert"}
                    </div>

                    <div className="text-[10px] text-slate-500">
                      Live
                    </div>
                  </div>

                  <div className="text-xs text-slate-400 mt-1">
                    {alert}
                  </div>

                  <div className="flex items-center gap-2 mt-2">
                    <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider bg-warning/15 text-warning">
                      Warning
                    </span>

                    <button className="text-[10px] text-slate-400 hover:text-white font-medium">
                      Acknowledge
                    </button>
                  </div>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Glass>
  );
}

/* ───────────────────────── AI Insights ───────────────────────── */
/* ───────────────────────── AI Insights ───────────────────────── */

function InsightsCard({ dashboard }: { dashboard: any }) {
  const analysis = dashboard?.insights;
  const backendInsights = analysis?.insights ?? [];
  const trends = analysis?.trends ?? {};

  return (
    <Glass className="p-5">
      <div className="flex items-center gap-3 mb-4">
        <div className="size-9 rounded-lg bg-neon/10 border border-neon/20 grid place-items-center text-neon">
          <Brain className="size-4" />
        </div>

        <div>
          <h2 className="font-display font-bold text-white">AI Insights</h2>
          <p className="text-xs text-slate-400">
            Risk score: {analysis?.risk_score ?? "--"} •{" "}
            {analysis?.overall_risk ?? "Loading"}
          </p>
        </div>
      </div>

      <div className="mb-4 p-3 rounded-xl bg-neon/10 border border-neon/20">
        <div className="text-[10px] uppercase tracking-wider font-bold text-neon">
          AI Operations Summary
        </div>

        <div className="text-xs text-slate-300 mt-2 leading-relaxed">
          {analysis?.summary ?? "Analyzing live system conditions..."}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 mb-4">
        <TrendBadge label="Current" value={trends.current_trend} />
        <TrendBadge label="Power" value={trends.power_trend} />
        <TrendBadge label="Reactive" value={trends.reactive_power_trend} />
      </div>

      <div className="space-y-3">
        {backendInsights.map((item: any, index: number) => (
          <div
            key={index}
            className="p-3 rounded-xl bg-white/[0.02] border border-white/5"
          >
            <div className="text-sm font-semibold text-white">
              {item.title}
            </div>

            <div className="text-xs text-slate-300 mt-1">
              {item.description}
            </div>

            <div className="text-xs text-slate-400 mt-2">
              Recommendation: {item.recommendation}
            </div>

            <div className="mt-2 flex items-center justify-between">
              <span className="text-[10px] uppercase tracking-wider font-bold text-energy">
                {item.severity} Risk
              </span>

              <span className="text-[10px] text-slate-400">
                {item.confidence}% confidence
              </span>
            </div>
          </div>
        ))}
      </div>
    </Glass>
  );
}


function TrendBadge({
  label,
  value,
}: {
  label: string;
  value?: any;
}) {
  const direction =
    value && typeof value === "object"
      ? value.direction
      : value || "stable";

  const changePct =
    value && typeof value === "object"
      ? value.change_pct
      : 0;

  const color =
    direction === "rising"
      ? "text-warning"
      : direction === "falling"
      ? "text-neon"
      : "text-energy";

  return (
    <div className="p-2 rounded-lg bg-white/[0.02] border border-white/5">
      <div className="text-[9px] uppercase tracking-widest text-slate-500">
        {label}
      </div>

      <div className={`text-[10px] font-bold uppercase mt-1 ${color}`}>
        {String(direction)}
      </div>

      <div className="text-[9px] text-slate-500 mt-1">
        {String(changePct)}% change
      </div>
    </div>
  );
}
/* ───────────────────────── AI Prediction ───────────────────────── */
function PredictionCard({ dashboard }: { dashboard: any }) {
  const prediction = dashboard?.insights?.prediction;

  const probability = prediction?.overload_probability ?? 0;
  const priority = prediction?.maintenance_priority ?? "Low";
  const timeToRisk = prediction?.estimated_time_to_risk ?? "Not projected";
  const confidence = prediction?.confidence ?? 83;
  const timeline = prediction?.timeline ?? [];

  const priorityColor =
    priority === "High"
      ? "text-warning"
      : priority === "Medium"
      ? "text-energy"
      : "text-slate-400";

  return (
    <Glass className="p-5">
      <div className="flex items-center gap-3 mb-4">
        <div className="size-9 rounded-lg bg-warning/10 border border-warning/20 grid place-items-center text-warning">
          <Brain className="size-4" />
        </div>

        <div>
          <h2 className="font-display font-bold text-white">AI Prediction</h2>
          <p className="text-xs text-slate-400">Predictive risk forecast</p>
        </div>
      </div>

      <div className="mb-4">
        <div className="flex items-center justify-between mb-2">
          <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold">
            Overload Probability
          </div>
          <div className="font-display text-lg font-bold text-white">
            {probability}%
          </div>
        </div>

        <div className="h-2 rounded-full bg-white/5 overflow-hidden">
          <div className="h-full bg-warning" style={{ width: `${probability}%` }} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 mb-4">
        <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
          <div className="text-[10px] uppercase tracking-widest text-slate-500">
            Maintenance Priority
          </div>
          <div className={`mt-1 text-sm font-bold ${priorityColor}`}>{priority}</div>
        </div>

        <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
          <div className="text-[10px] uppercase tracking-widest text-slate-500">
            Estimated Time to Risk
          </div>
          <div className="mt-1 text-sm font-bold text-white">{timeToRisk}</div>
        </div>

        <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
          <div className="text-[10px] uppercase tracking-widest text-slate-500">
            AI Confidence
          </div>
          <div className="mt-1 text-sm font-bold text-energy">{confidence}%</div>
        </div>
      </div>

      <div className="pt-4 border-t border-white/5">
        <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-3">
          Maintenance Timeline
        </div>

        <div className="space-y-3">
          {timeline.map((item: any, index: number) => (
            <div key={index} className="flex items-start gap-3">
              <div className="mt-1 size-2 rounded-full bg-energy shrink-0" />

              <div>
                <div className="text-xs font-bold text-white">
                  {item.day}
                </div>
                <div className="text-xs text-slate-400">
                  {item.status}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </Glass>
  );
}

/* ───────────────────────── Energy Flow ───────────────────────── */

function FlowCard({ dashboard }: { dashboard: any }) {
  const flow = dashboard?.energy_flow;

  const nodes = [
    {
      label: "Grid",
      value: `${flow?.grid ?? 0} kW`,
      icon: Zap,
      color: "warning" as const,
    },
  ];

  const loads = [
    {
      label: "Load",
      value: `${flow?.load ?? 0} kW`,
      icon: Factory,
    },
    {
      label: "Reactive Load",
      value: `${flow?.reactive_load ?? 0} kVAR`,
      icon: Activity,
    },
  ];

  return (
    <Glass className="p-5">
      <div className="flex items-center gap-3 mb-4">
        <div className="size-9 rounded-lg bg-energy/10 border border-energy/20 grid place-items-center text-energy">
          <Zap className="size-4" />
        </div>

        <div>
          <h2 className="font-display font-bold text-white">Energy Flow</h2>
          <p className="text-xs text-slate-400">
            Simulator Power Distribution
          </p>
        </div>
      </div>

      <div className="relative grid grid-cols-2 gap-3">
        <div className="space-y-2">
          <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-1">
            Source
          </div>

          {nodes.map((n) => (
            <FlowRow
              key={n.label}
              icon={n.icon}
              label={n.label}
              value={n.value}
              color={n.color}
            />
          ))}
        </div>

        <div className="space-y-2">
          <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-1">
            Load
          </div>

          {loads.map((n) => (
            <FlowRow
              key={n.label}
              icon={n.icon}
              label={n.label}
              value={n.value}
            />
          ))}
        </div>
      </div>

      <div className="mt-4 pt-4 border-t border-white/5 flex items-center justify-between">
        <div>
          <div className="text-[10px] uppercase tracking-widest text-slate-500">
            Status
          </div>

          <div className="font-display font-bold text-energy text-lg">
            {flow?.status ?? "--"}
          </div>
        </div>

        <div className="text-right">
          <div className="text-[10px] uppercase tracking-widest text-slate-500">
            Total Power
          </div>

          <div className="font-display font-bold text-white text-lg">
            {flow?.grid ?? 0} kW
          </div>
        </div>
      </div>
    </Glass>
  );
}

function FlowRow({
  icon: Icon,
  label,
  value,
  color = "neon",
}: {
  icon: any;
  label: string;
  value: string;
  color?: "neon" | "energy" | "warning";
}) {
  return (
    <div className="flex items-center gap-2 p-2 rounded-lg bg-white/[0.02] border border-white/5">
      <Icon className={`size-3.5 text-${color}`} />

      <div className="flex-1 min-w-0">
        <div className="text-[11px] text-slate-300 truncate">{label}</div>

        <div className="text-[10px] font-bold text-white tabular-nums">
          {value}
        </div>
      </div>
    </div>
  );
}

/* ───────────────────────── Equipment Health ───────────────────────── */

function HealthGauge({ dashboard }: { dashboard: any }) {
  const health = dashboard?.equipment_health ?? 0;

  const components = [
    {
      name: "Transformer T1",
      value: health,
    },
    {
      name: "Main Breaker",
      value: health,
    },
    {
      name: "Load Breaker",
      value: health,
    },
    {
      name: "Main Meter",
      value: health,
    },
  ];

  return (
    <Glass className="p-5">
      <div className="flex items-center gap-3 mb-5">
        <div className="size-9 rounded-lg bg-energy/10 border border-energy/20 grid place-items-center text-energy">
          <ShieldCheck className="size-4" />
        </div>

        <div>
          <h2 className="font-display font-bold text-white">
            Equipment Health
          </h2>

          <p className="text-xs text-slate-400">
            Live simulator equipment status
          </p>
        </div>
      </div>

      <div className="flex justify-center">
        <ResponsiveContainer width={220} height={220}>
          <RadialBarChart
            innerRadius="75%"
            outerRadius="100%"
            data={[{ value: health }]}
            startAngle={90}
            endAngle={-270}
          >
            <PolarAngleAxis
              type="number"
              domain={[0, 100]}
              angleAxisId={0}
              tick={false}
            />

            <RadialBar
              dataKey="value"
              cornerRadius={10}
              fill="#22c55e"
            />
          </RadialBarChart>
        </ResponsiveContainer>

        <div className="absolute mt-20 text-center">
          <div className="text-5xl font-bold text-white">
            {health}%
          </div>

          <div className="text-sm text-green-400 font-semibold">
            {health >= 90
              ? "OPTIMAL"
              : health >= 75
              ? "GOOD"
              : "WARNING"}
          </div>
        </div>
      </div>

      <div className="mt-6 space-y-3">
        {components.map((c) => (
          <div
            key={c.name}
            className="flex items-center gap-3"
          >
            <div className="w-32 text-sm text-slate-300">
              {c.name}
            </div>

            <div className="flex-1 h-2 rounded-full bg-white/10 overflow-hidden">
              <div
                className="h-full bg-green-500"
                style={{ width: `${c.value}%` }}
              />
            </div>

            <div className="w-10 text-right text-sm font-semibold text-white">
              {c.value}
            </div>
          </div>
        ))}
      </div>
    </Glass>
  );
}