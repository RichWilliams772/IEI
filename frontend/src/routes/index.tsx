import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Brain,
  Cpu,
  Gauge,
  Sparkles,
  Thermometer,
  Waves,
  Zap,
  ShieldCheck,
  TrendingUp,
  TrendingDown,
  CircleDot,
  Factory,
  Wind,
  Sun,
  Moon,
  Battery,
  ArrowRight,
} from "lucide-react";
import {
  AreaChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  RadialBarChart,
  RadialBar,
  PolarAngleAxis,
} from "recharts";

function useAnimatedNumber(targetValue: number, duration = 900, decimals = 2) {
  const [displayValue, setDisplayValue] = useState(targetValue);
  const currentValueRef = useRef(targetValue);

  useEffect(() => {
    const safeTarget = Number.isFinite(targetValue) ? targetValue : 0;
    const startValue = currentValueRef.current;
    const difference = safeTarget - startValue;
    const startTime = performance.now();

    let animationFrame = 0;

    const animate = (currentTime: number) => {
      const elapsed = currentTime - startTime;
      const progress = Math.min(elapsed / duration, 1);

      const easedProgress = 1 - Math.pow(1 - progress, 3);
      const nextValue = startValue + difference * easedProgress;
      const roundedValue = Number(nextValue.toFixed(decimals));

      currentValueRef.current = roundedValue;
      setDisplayValue(roundedValue);

      if (progress < 1) {
        animationFrame = requestAnimationFrame(animate);
      } else {
        currentValueRef.current = safeTarget;
        setDisplayValue(safeTarget);
      }
    };

    animationFrame = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(animationFrame);
    };
  }, [targetValue, duration, decimals]);

  return displayValue;
}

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

  const [theme, setTheme] = useState<"dark" | "light">("dark");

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
            Math.min(420, last.power + (Math.random() - 0.5) * 30),
          ),
          load: Math.max(
            120,
            Math.min(360, last.load + (Math.random() - 0.5) * 25),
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
          "http://127.0.0.1:8002/dashboard",
        );

        const historyResponse = await fetch("http://127.0.0.1:8002/history");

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
    <div
      className={`min-h-screen font-sans transition-colors duration-300 ${
        theme === "dark"
          ? "bg-obsidian text-slate-200"
          : "bg-slate-100 text-slate-900"
      }`}
    >
      <div className="fixed inset-0 pointer-events-none -z-10">
        <div className="absolute -top-40 -left-40 size-[520px] rounded-full bg-neon/15 blur-3xl" />
        <div className="absolute top-40 -right-40 size-[520px] rounded-full bg-energy/10 blur-3xl" />
        <div className="absolute bottom-0 left-1/3 size-[420px] rounded-full bg-warning/10 blur-3xl" />
      </div>

      <Header
        now={now}
        activePage={activePage}
        setActivePage={setActivePage}
        theme={theme}
        setTheme={setTheme}
        onLogout={() => {
          localStorage.removeItem("iei_auth");
          setIsLoggedIn(false);
        }}
      />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {activePage === "Overview" && (
          <>
            <KPIs dashboard={dashboard} onNavigate={() => setActivePage("Telemetry")}/>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <TelemetryCard data={history.length > 0 ? history : series} onNavigate={() => setActivePage("Telemetry")} />
              <AlertsCard dashboard={dashboard} onNavigate={() => setActivePage("Alerts")} /> 
              <ComponentsCard dashboard={dashboard} onNavigate={() => setActivePage("Equipment")}/>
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
          <TelemetryPage
            dashboard={dashboard}
            data={history.length > 0 ? history : series}
            
          />
        )}

        {activePage === "Equipment" && <ComponentsCard dashboard={dashboard} />}

        {activePage === "Alerts" && <AlertsPage dashboard={dashboard} />}

        {activePage === "Reports" && (
          <ReportsPage dashboard={dashboard} history={history} />
        )}
      </main>
    </div>
  );
}

/* ───────────────────────── Login Screen ───────────────────────── */

function LoginScreen({ onLogin }: { onLogin: () => void }) {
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

          <h1 className="font-display text-3xl font-bold text-white">IEI</h1>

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

          {error && <div className="text-warning text-sm">{error}</div>}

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
  theme,
  setTheme,
  onLogout,
}: {
  now: Date;
  activePage: string;
  setActivePage: (page: string) => void;
  theme: "dark" | "light";
  setTheme: (theme: "dark" | "light") => void;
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
          {["Overview", "Telemetry", "Equipment", "Alerts", "Reports"].map(
            (page) => (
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
            ),
          )}
        </nav>

        {/* Right Side */}
        <div className="flex items-center gap-3">
          <StatusBadge />
          <button
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            className="hidden sm:inline-flex items-center justify-center size-9 rounded-lg
             bg-white/5 border border-white/10
             text-slate-300 hover:text-white
             hover:bg-white/10 transition"
            aria-label="Toggle theme"
          >
            {theme === "dark" ? (
              <Sun className="size-4" />
            ) : (
              <Moon className="size-4" />
            )}
          </button>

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
              Last Updated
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
function Glass({
  className = "",
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      {...props}
      className={`relative rounded-2xl border border-white/10 bg-white/[0.03] backdrop-blur-xl shadow-[0_8px_32px_-12px_rgba(0,0,0,0.5)] ${className}`}
    >
      <div className="absolute inset-x-6 -top-px h-px bg-gradient-to-r from-transparent via-white/20 to-transparent" />

      {children}
    </div>
  );
}

/* ───────────────────────── KPIs ───────────────────────── */
function KPIs({ dashboard, onNavigate, }: { dashboard: any; onNavigate?: () => void; }) {
  const percent = (value: number, max: number) =>
    Math.min(Math.max((value / max) * 100, 0), 100);

  const voltage = Number(dashboard?.voltage ?? 0);
  const current = Number(dashboard?.current ?? 0);
  const frequency = Number(dashboard?.frequency ?? 0);
  const activePower = Number(dashboard?.active_power ?? 0);

  const kpis: {
    label: string;
    value: number;
    unit: string;
    delta: string;
    trend: "flat" | "up" | "down";
    icon: React.ElementType;
    color: "warning" | "neon" | "energy";
    bar: number;
  }[] = [
    {
      label: "Voltage",
      value: voltage,
      unit: "V",
      delta:
        voltage >= 470 && voltage <= 490
          ? "Nominal"
          : "Check",
      trend:
        voltage >= 470 && voltage <= 490
          ? "flat"
          : "up",
      icon: Zap,
      color: "warning",
      bar: percent(voltage, 600),
    },
    {
      label: "Current",
      value: current,
      unit: "A",
      delta: current < 750 ? "Normal" : "High",
      trend: current < 750 ? "flat" : "up",
      icon: Gauge,
      color: "neon",
      bar: percent(current, 1000),
    },
    {
      label: "Frequency",
      value: frequency,
      unit: "Hz",
      delta:
        frequency >= 59.8 && frequency <= 60.2
          ? "Stable"
          : "Drift",
      trend:
        frequency >= 59.8 && frequency <= 60.2
          ? "flat"
          : "down",
      icon: Waves,
      color: "energy",
      bar: percent(frequency, 70),
    },
    {
      label: "Active Power",
      value: activePower,
      unit: "kW",
      delta:
        activePower < 350
          ? "Normal"
          : "High Load",
      trend:
        activePower < 350
          ? "flat"
          : "up",
      icon: Zap,
      color: "energy",
      bar: percent(activePower, 500),
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {kpis.map((kpi) => (
        <KPICard
          key={kpi.label}
          label={kpi.label}
          value={kpi.value}
          unit={kpi.unit}
          delta={kpi.delta}
          trend={kpi.trend}
          icon={kpi.icon}
          color={kpi.color}
          bar={kpi.bar}
          onNavigate={onNavigate}
        />
      ))}
    </div>
  );
}
/*_______________________________KPI Cards__________________*/
function KPICard({
  label,
  value,
  unit,
  delta,
  trend,
  icon: Icon,
  color,
  bar,
  onNavigate,
}: {
  label: string;
  value: number;
  unit: string;
  delta: string;
  trend: "up" | "down" | "flat";
  icon: React.ElementType;
  color: "warning" | "neon" | "energy";
  bar: number;
  onNavigate?: () => void;
}) {
  const animatedValue = useAnimatedNumber(value, 900, 2);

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
    <Glass className="p-5">
      <div className="mb-4 flex items-start justify-between">
        <div
          className={`grid size-10 place-items-center rounded-xl border
            ${colorStyles[color].bg}
            ${colorStyles[color].text}
            ${colorStyles[color].border}`}
        >
          <Icon className="size-5" />
        </div>

        <div
          className={`flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider ${
            trend === "up"
              ? "text-energy"
              : trend === "down"
                ? "text-warning"
                : "text-slate-400"
          }`}
        >
          {trend === "up" && <TrendingUp className="size-3" />}
          {trend === "down" && <TrendingDown className="size-3" />}
          {trend === "flat" && <CircleDot className="size-3" />}
          {delta}
        </div>
      </div>

      <div className="text-[10px] font-bold uppercase tracking-[0.18em] text-slate-400">
        {label}
      </div>

      <div className="mt-1 flex items-baseline gap-1.5">
        <div className="font-display text-3xl font-bold tabular-nums text-white">
          {animatedValue.toFixed(2)}
        </div>

        <div className="text-sm text-slate-500">{unit}</div>
      </div>

      <div className="mt-4 h-1 overflow-hidden rounded-full bg-white/5">
        <div
          className={`h-full transition-all duration-1000 ease-out ${colorStyles[color].bar}`}
          style={{ width: `${bar}%` }}
        />
      </div>
    </Glass>
  );
}
/* ───────────────────────── Telemetry ───────────────────────── */
function TelemetryCard({ data, onNavigate, }: { data: any[]; onNavigate?: () => void; }) {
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

          <XAxis dataKey="t" axisLine={false} tickLine={false} />

          <YAxis axisLine={false} tickLine={false} />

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
            isAnimationActive
            animationDuration={1200}
            animationEasing="ease-out"
          />

          <Area
            type="natural"
            dataKey="reactive_power"
            name="Reactive Power"
            stroke="#3b82f6"
            fill="#3b82f6"
            fillOpacity={0.1}
            connectNulls={false}
            isAnimationActive
            animationDuration={1200}
            animationEasing="ease-out"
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
            isAnimationActive
            animationDuration={1200}
            animationEasing="ease-out"       
          />
        </AreaChart>
      </ResponsiveContainer>
    </Glass>
  );
}
/* ───────────────────────── Telemetry Page ───────────────────────── */

function TelemetryPage({ dashboard, data }: { dashboard: any; data: any[] }) {
  const [timeRange, setTimeRange] = useState("Last Hour");

  const voltage = Number(dashboard?.voltage ?? 0);
  const current = Number(dashboard?.current ?? 0);
  const frequency = Number(dashboard?.frequency ?? 0);
  const activePower = Number(dashboard?.active_power ?? 0);
  const reactivePower = Number(dashboard?.reactive_power ?? 0);

  const powerFactor =
    activePower > 0
      ? activePower /
        Math.sqrt(activePower * activePower + reactivePower * reactivePower)
      : 0;

  const chartData = data.map((item) => ({
    time: item.timestamp
      ? new Date(item.timestamp).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })
      : item.t,
    activePower: Number(item.active_power ?? item.power ?? 0),
    reactivePower: Number(item.reactive_power ?? item.load ?? 0),
  }));

  const lastPoint = chartData[chartData.length - 1];

  const forecastData = lastPoint
    ? Array.from({ length: 5 }, (_, index) => ({
        time: `+${index + 1}`,
        activePower: null,
        reactivePower: null,
        forecastPower: lastPoint.activePower + (index + 1) * 5,
      }))
    : [];

  const combinedData = [
    ...chartData.map((item, index) => ({
      ...item,
      forecastPower: index === chartData.length - 1 ? item.activePower : null,
    })),
    ...forecastData,
  ];

  const loadPercentage = Math.min(100, Math.round((current / 800) * 100));

  const reactivePercentage = Math.min(
    100,
    Math.round((reactivePower / 250) * 100),
  );

  const equipmentHealth = Number(dashboard?.equipment_health ?? 0);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-white">
            Telemetry Monitoring
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Live electrical measurements, historical trends, and predictive
            forecasting
          </p>
        </div>

        <select
          value={timeRange}
          onChange={(event) => setTimeRange(event.target.value)}
          className="rounded-xl border border-white/10 bg-slate-900 px-4 py-2 text-sm text-white outline-none"
        >
          <option>Last 15 Minutes</option>
          <option>Last Hour</option>
          <option>Last 24 Hours</option>
          <option>Last 7 Days</option>
        </select>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <TelemetryMetric
          label="Voltage"
          value={voltage}
          unit="V"
          status="Stable"
        />

        <TelemetryMetric
          label="Current"
          value={current}
          unit="A"
          status={current > 750 ? "Elevated" : "Normal"}
        />

        <TelemetryMetric
          label="Frequency"
          value={frequency}
          unit="Hz"
          status={frequency >= 59.8 && frequency <= 60.2 ? "Stable" : "Warning"}
        />

        <TelemetryMetric
          label="Power Factor"
          value={powerFactor}
          unit=""
          status={powerFactor >= 0.9 ? "Efficient" : "Needs Review"}
        />
      </div>

      {/* Main Chart */}
      <Glass className="p-5">
        <div className="mb-5">
          <h2 className="font-display text-lg font-bold text-white">
            Power Trend Analysis
          </h2>

          <p className="text-sm text-slate-400">
            Active, reactive, and AI forecasted power
          </p>
        </div>

        <ResponsiveContainer width="100%" height={360}>
          <AreaChart data={combinedData}>
            <CartesianGrid
              stroke="#334155"
              strokeDasharray="3 3"
              opacity={0.25}
            />

            <XAxis
              dataKey="time"
              axisLine={false}
              tickLine={false}
              minTickGap={30}
            />

            <YAxis axisLine={false} tickLine={false} />

            <Tooltip
              contentStyle={{
                background: "#111827",
                border: "1px solid #334155",
                borderRadius: "10px",
              }}
            />

            <Area
              type="natural"
              dataKey="activePower"
              name="Active Power"
              stroke="#22c55e"
              fill="#22c55e"
              fillOpacity={0.15}
              connectNulls={false}
            />

            <Area
              type="natural"
              dataKey="reactivePower"
              name="Reactive Power"
              stroke="#3b82f6"
              fill="#3b82f6"
              fillOpacity={0.08}
              connectNulls={false}
            />

            <Line
              type="natural"
              dataKey="forecastPower"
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

      {/* Gauges */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <TelemetryGauge
          label="System Load"
          value={loadPercentage}
          detail={`${current.toFixed(2)} A`}
        />

        <TelemetryGauge
          label="Reactive Demand"
          value={reactivePercentage}
          detail={`${reactivePower.toFixed(2)} kVAR`}
        />

        <TelemetryGauge
          label="Equipment Health"
          value={equipmentHealth}
          detail={
            equipmentHealth >= 90
              ? "Optimal"
              : equipmentHealth >= 70
                ? "Monitor"
                : "Critical"
          }
        />
      </div>

      {/* AI Insights */}
      <Glass className="p-5">
        <div className="mb-4 flex items-center gap-3">
          <div className="grid size-9 place-items-center rounded-lg border border-neon/20 bg-neon/10 text-neon">
            <Brain className="size-4" />
          </div>

          <div>
            <h2 className="font-display font-bold text-white">
              AI Telemetry Insights
            </h2>
            <p className="text-xs text-slate-400">
              Automated interpretation of live system behavior
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <TelemetryInsight
            title="Voltage Stability"
            description={
              voltage >= 450 && voltage <= 14000
                ? "Voltage remains within the expected operating range."
                : "Voltage deviation requires operator review."
            }
          />

          <TelemetryInsight
            title="Current Loading"
            description={
              current > 750
                ? "Current draw is elevated. Review feeder loading."
                : "Current demand remains within normal limits."
            }
          />

          <TelemetryInsight
            title="Power Quality"
            description={
              powerFactor >= 0.9
                ? "Power factor indicates efficient electrical operation."
                : "Power factor correction may improve system efficiency."
            }
          />

          <TelemetryInsight
            title="Forecast"
            description={`Projected active power may reach approximately ${
              activePower + 25
            } kW over the next five intervals.`}
          />
        </div>
      </Glass>
    </div>
  );
}

function TelemetryMetric({
  label,
  value,
  unit,
  status,
}: {
  label: string;
  value: number;
  unit: string;
  status: string;
}) {
  const animatedValue = useAnimatedNumber(value, 900, 2);

  return (
    <Glass className="p-4">
      <div className="text-[10px] font-bold uppercase tracking-widest text-slate-500">
        {label}
      </div>

      <div className="mt-2 flex items-end gap-2">
        <div className="font-display text-2xl font-bold tabular-nums text-white">
          {animatedValue.toFixed(2)}
        </div>

        {unit && <div className="pb-1 text-xs text-slate-400">{unit}</div>}
      </div>

      <div className="mt-3 text-xs font-semibold text-energy">{status}</div>
    </Glass>
  );
}

function TelemetryGauge({
  label,
  value,
  detail,
}: {
  label: string;
  value: number;
  detail: string;
}) {
  const normalizedValue = Math.max(0, Math.min(100, value));

  return (
    <Glass className="p-5">
      <div className="flex items-center justify-between">
        <div className="text-sm font-bold text-white">{label}</div>

        <div className="font-display text-lg font-bold text-white">
          {normalizedValue}%
        </div>
      </div>

      <div className="mt-4 h-2 overflow-hidden rounded-full bg-white/5">
        <div
          className="h-full bg-energy transition-all duration-1000 ease-out"
          style={{ width: `${normalizedValue}%` }}
        />
      </div>

      <div className="mt-3 text-xs text-slate-400">{detail}</div>
    </Glass>
  );
}

function TelemetryInsight({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-xl border border-white/5 bg-white/[0.02] p-4">
      <div className="text-sm font-bold text-white">{title}</div>

      <div className="mt-2 text-xs leading-relaxed text-slate-400">
        {description}
      </div>
    </div>
  );
}

/* ───────────────────────── Alerts Page ───────────────────────── */
function AlertsPage({
  dashboard,
}: {
  dashboard: any;
}) {
  const alerts = Array.isArray(dashboard?.alerts)
    ? dashboard.alerts
    : [];

  const [selectedAlert, setSelectedAlert] = useState<any>(null);

  useEffect(() => {
    if (alerts.length === 0) {
      setSelectedAlert(null);
      return;
    }

    setSelectedAlert((current: any) => {
      if (!current) {
        return alerts[0];
      }

      const stillExists = alerts.some(
        (alert: any) =>
          alert?.title === current?.title
      );

      return stillExists ? current : alerts[0];
    });
  }, [alerts]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">
          Alert Management Center
        </h1>

        <p className="mt-1 text-sm text-slate-400">
          Live alarms, AI diagnosis and operator recommendations.
        </p>
      </div>

      {alerts.length === 0 ? (
        <Glass className="p-8">
          <div className="flex min-h-[320px] flex-col items-center justify-center text-center">
            <div className="grid size-14 place-items-center rounded-full border border-energy/20 bg-energy/10 text-energy">
              <ShieldCheck className="size-7" />
            </div>

            <h2 className="mt-5 text-xl font-bold text-white">
              No Active Alerts
            </h2>

            <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-400">
              The system is operating normally. No alarms currently
              require operator attention.
            </p>

            <div className="mt-5 rounded-full border border-energy/20 bg-energy/10 px-4 py-2 text-xs font-bold uppercase tracking-wider text-energy">
              All Systems Nominal
            </div>
          </div>
        </Glass>
      ) : (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <Glass className="p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-bold text-white">
                Active Alerts
              </h2>

              <span className="rounded-full border border-warning/20 bg-warning/10 px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-warning">
                {alerts.length} Active
              </span>
            </div>

            <div className="space-y-3">
              {alerts.map((alert: any, index: number) => {
                const title =
                  typeof alert === "string"
                    ? alert
                    : alert?.title ?? "System Alert";

                const severity =
                  typeof alert === "string"
                    ? "Warning"
                    : alert?.severity ?? "Warning";

                const time =
                  typeof alert === "string"
                    ? "Live"
                    : alert?.time ?? "Live";

                const isSelected =
                  selectedAlert === alert;

                return (
                  <button
                    key={`${title}-${index}`}
                    onClick={() => setSelectedAlert(alert)}
                    className={`w-full rounded-xl border p-4 text-left transition ${
                      isSelected
                        ? "border-warning/40 bg-warning/10"
                        : "border-white/5 bg-white/[0.02] hover:bg-white/[0.05]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="font-semibold text-white">
                        {title}
                      </div>

                      <div className="text-xs font-semibold text-warning">
                        {severity}
                      </div>
                    </div>

                    <div className="mt-2 text-xs text-slate-400">
                      {time}
                    </div>
                  </button>
                );
              })}
            </div>
          </Glass>

          <Glass className="p-5 xl:col-span-2">
            {selectedAlert && (
              <>
                <h2 className="text-xl font-bold text-white">
                  {typeof selectedAlert === "string"
                    ? selectedAlert
                    : selectedAlert?.title ?? "System Alert"}
                </h2>

                <div className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2">
                  <DetailRow
                    label="Severity"
                    value={
                      typeof selectedAlert === "string"
                        ? "Warning"
                        : selectedAlert?.severity ?? "Warning"
                    }
                  />

                  <DetailRow
                    label="Status"
                    value={
                      typeof selectedAlert === "string"
                        ? "Active"
                        : selectedAlert?.status ?? "Active"
                    }
                  />

                  <DetailRow
                    label="Detected"
                    value={
                      typeof selectedAlert === "string"
                        ? "Live"
                        : selectedAlert?.time ?? "Live"
                    }
                  />

                  <DetailRow
                    label="Equipment"
                    value={
                      typeof selectedAlert === "string"
                        ? "System"
                        : selectedAlert?.component ?? "System"
                    }
                  />
                </div>

                <div className="mt-8 rounded-xl border border-neon/20 bg-neon/10 p-5">
                  <div className="text-xs font-bold uppercase tracking-widest text-neon">
                    AI Root Cause
                  </div>

                  <div className="mt-2 text-slate-300">
                    {typeof selectedAlert === "string"
                      ? selectedAlert
                      : selectedAlert?.ai_reason ??
                        "An abnormal operating condition was detected."}
                  </div>
                </div>

                <div className="mt-5 rounded-xl border border-warning/20 bg-warning/10 p-5">
                  <div className="text-xs font-bold uppercase tracking-widest text-warning">
                    Recommended Action
                  </div>

                  <div className="mt-2 text-slate-300">
                    {typeof selectedAlert === "string"
                      ? "Review the affected system and continue monitoring."
                      : selectedAlert?.recommendation ??
                        "Review the affected equipment and continue monitoring."}
                  </div>
                </div>
              </>
            )}
          </Glass>
        </div>
      )}
    </div>
  );
}
/* ───────────────────────── Equipment Dashboard ───────────────────────── */

function ComponentsCard({ dashboard, onNavigate, }: { dashboard: any; onNavigate?: () => void; }) {
  const components = dashboard?.components ?? {};
  const componentEntries = Object.entries(components);

  const [selectedKey, setSelectedKey] = useState("");

  useEffect(() => {
    if (componentEntries.length && !selectedKey) {
      setSelectedKey(componentEntries[0][0]);
    }
  }, [componentEntries, selectedKey]);

  const selectedComponent: any = components[selectedKey];

  const voltage = Number(selectedComponent?.voltage ?? 0);
  const current = Number(selectedComponent?.current ?? 0);
  const frequency = Number(selectedComponent?.frequency ?? 60);
  const realPower = Number(selectedComponent?.real_power ?? 0);
  const reactivePower = Number(selectedComponent?.reactive_power ?? 0);
  const powerFactor = Number(selectedComponent?.power_factor ?? 1);

  let health = 100;

  if (selectedComponent?.energized === false) {
    health = 0;
  } else {
    if (voltage > 0 && (voltage < 450 || voltage > 14000)) health -= 15;
    if (current > 750) health -= 20;
    if (frequency < 59.8 || frequency > 60.2) health -= 15;
    if (realPower > 250) health -= 10;
    if (reactivePower > 150) health -= 10;
    if (powerFactor < 0.85) health -= 10;
  }

  health = Math.max(0, Math.min(100, health));

  const failureRisk = health < 70 ? "High" : health < 90 ? "Medium" : "Low";
  const animatedHealth = useAnimatedNumber(health, 1200, 0);

  const maintenancePriority =
    failureRisk === "High"
      ? "Immediate"
      : failureRisk === "Medium"
        ? "Medium"
        : "Low";

  const nextInspection =
    failureRisk === "High"
      ? "Within 24 hours"
      : failureRisk === "Medium"
        ? "7 days"
        : "30 days";

  const recommendation =
    failureRisk === "High"
      ? "Schedule immediate inspection and reduce equipment loading."
      : failureRisk === "Medium"
        ? "Monitor electrical loading and schedule preventive maintenance."
        : "Continue normal monitoring.";

  const healthColor =
    health >= 95 ? "bg-energy" : health >= 80 ? "bg-warning" : "bg-red-500";

  return (

    <Glass
  onClick={onNavigate}
  onKeyDown={(event) => {
    if (
      onNavigate &&
      (event.key === "Enter" || event.key === " ")
    ) {
      event.preventDefault();
      onNavigate();
    }
  }}
  role={onNavigate ? "button" : undefined}
  tabIndex={onNavigate ? 0 : undefined}
  className={`p-5 lg:col-span-2 ${
    onNavigate
      ? "cursor-pointer transition duration-200 hover:border-energy/30 focus:outline-none focus:ring-2 focus:ring-energy/40"
      : ""
  }`}
>
      <div className="flex items-center gap-3 mb-5">
        <div className="size-9 rounded-lg bg-energy/10 border border-energy/20 grid place-items-center text-energy">
          <Cpu className="size-4" />
        </div>

        <div>
          <h2 className="font-display font-bold text-white">
            Equipment Dashboard
          </h2>
          <p className="text-xs text-slate-400">
            Asset health, simulator telemetry, and AI maintenance assessment
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-1 space-y-2 max-h-[520px] overflow-y-auto pr-1">
          {componentEntries.map(([key, component]: any) => (
            <button
              key={key}
              onClick={() => setSelectedKey(key)}
              className={`w-full text-left p-4 rounded-xl border transition ${
                selectedKey === key
                  ? "bg-energy/10 border-energy/40"
                  : "bg-white/[0.02] border-white/5 hover:bg-white/[0.05]"
              }`}
            >
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-bold text-white">
                    {component.name ?? key}
                  </div>
                  <div className="text-[10px] uppercase tracking-widest text-slate-500">
                    {component.type ?? "Component"}
                  </div>
                </div>

                <span
                  className={`text-[10px] font-bold uppercase ${
                    component.energized ? "text-energy" : "text-warning"
                  }`}
                >
                  {component.energized ? "Online" : "Offline"}
                </span>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                <div className="rounded-lg bg-white/[0.03] p-2">
                  <div className="text-slate-500">Voltage</div>
                  <div className="font-semibold text-white">
                    {component.voltage ?? 0} V
                  </div>
                </div>

                <div className="rounded-lg bg-white/[0.03] p-2">
                  <div className="text-slate-500">Power</div>
                  <div className="font-semibold text-white">
                    {Number(component.real_power ?? 0).toFixed(0)} kW
                  </div>
                </div>
              </div>
            </button>
          ))}
        </div>

        {selectedComponent ? (
          <div className="xl:col-span-2 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-1 rounded-xl bg-white/[0.02] border border-white/5 p-5 flex flex-col items-center justify-center">
                <div className="relative size-36 rounded-full border-[14px] border-white/10 grid place-items-center">
                  <div
                    className={`absolute inset-[-14px] rounded-full border-[14px] ${healthColor} border-t-transparent rotate-45`}
                  />
                  <div className="relative text-center">
                    <div className="text-4xl font-bold text-white">
                      {animatedHealth.toFixed(0)}%%
                    </div>
                    <div className="text-[10px] uppercase tracking-widest text-slate-400">
                      Health
                    </div>
                  </div>
                </div>

                <div className="mt-4 text-sm font-bold text-white">
                  {selectedComponent.name ?? selectedKey}
                </div>

                <div className="text-[10px] uppercase tracking-widest text-slate-500">
                  {selectedComponent.type ?? "Component"}
                </div>
              </div>

              <div className="md:col-span-2 rounded-xl bg-white/[0.02] border border-white/5 p-5">
                <h3 className="font-bold text-white mb-4">
                  Live Electrical Measurements
                </h3>

                <DetailRow
                  label="Status"
                  value={selectedComponent.energized ? "Energized" : "Offline"}
                />

                <DetailRow label="Voltage" value={`${voltage} V`} />
                <DetailRow label="Frequency" value={`${frequency} Hz`} />

                {current > 0 && (
                  <DetailRow
                    label="Current"
                    value={`${current.toFixed(2)} A`}
                  />
                )}

                {realPower > 0 && (
                  <DetailRow
                    label="Real Power"
                    value={`${realPower.toFixed(2)} kW`}
                  />
                )}

                {reactivePower > 0 && (
                  <DetailRow
                    label="Reactive Power"
                    value={`${reactivePower.toFixed(2)} kVAR`}
                  />
                )}

                {selectedComponent.power_factor != null && (
                  <DetailRow
                    label="Power Factor"
                    value={powerFactor.toFixed(2)}
                  />
                )}
              </div>
            </div>

            <div className="rounded-xl bg-white/[0.02] border border-white/5 p-5">
              <h3 className="font-bold text-white mb-4">
                AI Equipment Assessment
              </h3>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-4">
                <div className="rounded-xl bg-white/[0.03] border border-white/5 p-3">
                  <div className="text-[10px] uppercase tracking-widest text-slate-500">
                    Failure Risk
                  </div>
                  <div className="mt-1 text-sm font-bold text-white">
                    {failureRisk}
                  </div>
                </div>

                <div className="rounded-xl bg-white/[0.03] border border-white/5 p-3">
                  <div className="text-[10px] uppercase tracking-widest text-slate-500">
                    Priority
                  </div>
                  <div className="mt-1 text-sm font-bold text-white">
                    {maintenancePriority}
                  </div>
                </div>

                <div className="rounded-xl bg-white/[0.03] border border-white/5 p-3">
                  <div className="text-[10px] uppercase tracking-widest text-slate-500">
                    Next Inspection
                  </div>
                  <div className="mt-1 text-sm font-bold text-white">
                    {nextInspection}
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-neon/10 border border-neon/20 p-4">
                <div className="text-[10px] uppercase tracking-widest text-neon font-bold">
                  Recommendation
                </div>

                <div className="text-sm text-slate-300 mt-2 leading-relaxed">
                  {recommendation}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="xl:col-span-2 text-sm text-slate-400">
            No component selected.
          </div>
        )}
      </div>
    </Glass>
  );
}
/* ───────────────────────── Reports Page ───────────────────────── */

function ReportsPage({
  dashboard,
  history,
}: {
  dashboard: any;
  history: any[];
}) {
  const alerts = dashboard?.alerts ?? [];
  const insights = dashboard?.insights ?? {};
  const prediction = insights?.prediction ?? {};

  const equipmentHealth = Number(dashboard?.equipment_health ?? 0);

  const criticalAlerts = alerts.filter((alert: any) => {
    if (typeof alert === "string") {
      return alert.toLowerCase().includes("critical");
    }

    return String(alert?.severity ?? "").toLowerCase() === "critical";
  }).length;

  const overloadProbability = Number(prediction?.overload_probability ?? 0);

  const maintenancePriority = prediction?.maintenance_priority ?? "Low";

  const summary =
    insights?.summary ??
    "The electrical system is operating within monitored limits. Continue reviewing live telemetry, equipment health, and predictive maintenance indicators.";

  const generateCsv = () => {
    if (!history.length) {
      window.alert("No telemetry history is available to export.");
      return;
    }

    const headers = [
      "timestamp",
      "voltage",
      "current",
      "frequency",
      "active_power",
      "reactive_power",
      "equipment_health",
    ];

    const rows = history.map((item) =>
      headers
        .map((header) => {
          const value = item?.[header] ?? "";
          return `"${String(value).replace(/"/g, '""')}"`;
        })
        .join(","),
    );

    const csv = [headers.join(","), ...rows].join("\n");

    const blob = new Blob([csv], {
      type: "text/csv;charset=utf-8;",
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = `iei-telemetry-report-${new Date()
      .toISOString()
      .slice(0, 10)}.csv`;

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    URL.revokeObjectURL(url);
  };

  const printReport = () => {
    window.print();
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-white">
            System Report Center
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Operational summaries, predictive risk, and exportable telemetry
            reports
          </p>
        </div>

        <div className="text-xs text-slate-500">
          Generated {new Date().toLocaleString()}
        </div>
      </div>

      {/* Report KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <ReportMetric
          label="System Health"
          value={`${equipmentHealth}%`}
          detail={
            equipmentHealth >= 90
              ? "Optimal"
              : equipmentHealth >= 70
                ? "Monitor"
                : "Critical"
          }
        />

        <ReportMetric
          label="Active Alerts"
          value={String(alerts.length)}
          detail={`${criticalAlerts} critical`}
        />

        <ReportMetric
          label="Overload Risk"
          value={`${overloadProbability}%`}
          detail="Predictive probability"
        />

        <ReportMetric
          label="Maintenance Priority"
          value={maintenancePriority}
          detail="AI recommendation"
        />
      </div>

      {/* Executive Summary */}
      <Glass className="p-6">
        <div className="mb-4 flex items-center gap-3">
          <div className="grid size-10 place-items-center rounded-xl border border-neon/20 bg-neon/10 text-neon">
            <Brain className="size-5" />
          </div>

          <div>
            <h2 className="font-display text-lg font-bold text-white">
              AI Executive Summary
            </h2>

            <p className="text-xs text-slate-400">
              Automated operational assessment
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-neon/20 bg-neon/10 p-5">
          <p className="text-sm leading-7 text-slate-300">{summary}</p>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2">
          <ReportFinding
            title="Electrical Condition"
            description={`Voltage is ${Number(dashboard?.voltage ?? 0).toFixed(
              2,
            )} V, current is ${Number(dashboard?.current ?? 0).toFixed(
              2,
            )} A, and frequency is ${Number(dashboard?.frequency ?? 0).toFixed(
              2,
            )} Hz.`}
          />

          <ReportFinding
            title="Power Demand"
            description={`Active power is ${Number(
              dashboard?.active_power ?? 0,
            ).toFixed(2)} kW with ${Number(
              dashboard?.reactive_power ?? 0,
            ).toFixed(2)} kVAR reactive demand.`}
          />

          <ReportFinding
            title="Predictive Risk"
            description={`Estimated overload probability is ${overloadProbability}% with ${maintenancePriority.toLowerCase()} maintenance priority.`}
          />

          <ReportFinding
            title="Telemetry Coverage"
            description={`${history.length} recent telemetry records are available for analysis and export.`}
          />
        </div>
      </Glass>

      {/* Report Actions */}
      <Glass className="p-6">
        <div className="mb-5">
          <h2 className="font-display text-lg font-bold text-white">
            Report Actions
          </h2>

          <p className="mt-1 text-sm text-slate-400">
            Export telemetry data or print the current system report
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <button
            onClick={generateCsv}
            className="rounded-xl border border-energy/30 bg-energy/10 p-5 text-left transition hover:bg-energy/15"
          >
            <div className="text-sm font-bold text-white">Download CSV</div>

            <div className="mt-2 text-xs leading-relaxed text-slate-400">
              Export recent voltage, current, frequency, power, and
              equipment-health history.
            </div>
          </button>

          <button
            onClick={printReport}
            className="rounded-xl border border-neon/30 bg-neon/10 p-5 text-left transition hover:bg-neon/15"
          >
            <div className="text-sm font-bold text-white">Print / Save PDF</div>

            <div className="mt-2 text-xs leading-relaxed text-slate-400">
              Open the browser print dialog and save this report as a PDF.
            </div>
          </button>

          <div className="rounded-xl border border-white/5 bg-white/[0.02] p-5">
            <div className="text-sm font-bold text-white">Report Status</div>

            <div className="mt-2 text-xs leading-relaxed text-slate-400">
              Live report data is synchronized with the simulator and FastAPI
              backend.
            </div>
          </div>
        </div>
      </Glass>
    </div>
  );
}
/*_____________________________Helper Function__________________*/
function ReportMetric({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <Glass className="p-5">
      <div className="text-[10px] font-bold uppercase tracking-widest text-slate-500">
        {label}
      </div>

      <div className="mt-2 font-display text-2xl font-bold text-white">
        {value}
      </div>

      <div className="mt-2 text-xs text-energy">{detail}</div>
    </Glass>
  );
}

function ReportFinding({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-xl border border-white/5 bg-white/[0.02] p-4">
      <div className="text-sm font-bold text-white">{title}</div>

      <div className="mt-2 text-xs leading-relaxed text-slate-400">
        {description}
      </div>
    </div>
  );
}

/* ───────────────────────── Detail Row ─────────────────────────*/

function DetailRow({ label, value }: { label: string; value: any }) {
  return (
    <div className="flex justify-between items-center px-3 py-3 text-sm">
      <span className="text-slate-400">{label}</span>
      <span className="font-medium text-white">{value}</span>
    </div>
  );
}

/* ───────────────────────── Alerts ───────────────────────── */
function AlertsCard({ dashboard, onNavigate, }: { dashboard: any; onNavigate?: () => void;}) {
  const backendAlerts = dashboard?.alerts ?? [];

  const alertTitles: Record<string, string> = {
    "High temperature detected": "High Temperature",
    "High pressure detected": "Pressure Spike",
    "Equipment health warning": "Equipment Health Warning",
    "Frequency instability detected": "Frequency Instability",
  };

  return (
    <Glass
  onClick={onNavigate}
  onKeyDown={(event) => {
    if (
      onNavigate &&
      (event.key === "Enter" || event.key === " ")
    ) {
      event.preventDefault();
      onNavigate();
    }
  }}
  role={onNavigate ? "button" : undefined}
  tabIndex={onNavigate ? 0 : undefined}
  className={`p-5 ${
    onNavigate
      ? "cursor-pointer transition duration-200 hover:-translate-y-0.5 hover:border-warning/30 focus:outline-none focus:ring-2 focus:ring-warning/40"
      : ""
  }`}
>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="size-9 rounded-lg bg-warning/10 border border-warning/20 grid place-items-center text-warning">
            <AlertTriangle className="size-4" />
          </div>

          <div>
            <h2 className="font-display font-bold text-white">Active Alerts</h2>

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

                    <div className="text-[10px] text-slate-500">Live</div>
                  </div>

                  <div className="text-xs text-slate-400 mt-1">{alert}</div>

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
            <div className="text-sm font-semibold text-white">{item.title}</div>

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

function TrendBadge({ label, value }: { label: string; value?: any }) {
  const direction =
    value && typeof value === "object" ? value.direction : value || "stable";

  const changePct = value && typeof value === "object" ? value.change_pct : 0;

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
          <div
            className="h-full bg-warning"
            style={{ width: `${probability}%` }}
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 mb-4">
        <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
          <div className="text-[10px] uppercase tracking-widest text-slate-500">
            Maintenance Priority
          </div>
          <div className={`mt-1 text-sm font-bold ${priorityColor}`}>
            {priority}
          </div>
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
          <div className="mt-1 text-sm font-bold text-energy">
            {confidence}%
          </div>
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
                <div className="text-xs font-bold text-white">{item.day}</div>
                <div className="text-xs text-slate-400">{item.status}</div>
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
          <p className="text-xs text-slate-400">Simulator Power Distribution</p>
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

            <RadialBar dataKey="value" cornerRadius={10} fill="#22c55e" />
          </RadialBarChart>
        </ResponsiveContainer>

        <div className="absolute mt-20 text-center">
          <div className="text-5xl font-bold text-white">{health}%</div>

          <div className="text-sm text-green-400 font-semibold">
            {health >= 90 ? "OPTIMAL" : health >= 75 ? "GOOD" : "WARNING"}
          </div>
        </div>
      </div>

      <div className="mt-6 space-y-3">
        {components.map((c) => (
          <div key={c.name} className="flex items-center gap-3">
            <div className="w-32 text-sm text-slate-300">{c.name}</div>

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