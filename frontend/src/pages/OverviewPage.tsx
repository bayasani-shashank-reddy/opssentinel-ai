import React, { useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  Play,
  ShieldAlert,
  ShieldCheck,
  Zap,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import type { OverviewResponse, PageKey } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  overview: OverviewResponse | null;
  busy: boolean;
  onTriggerScenario: (scenarioKey: string, failureDrillMode: string | null) => void;
  onNavigate: (page: PageKey, incidentCode?: string) => void;
}

export const OverviewPage: React.FC<Props> = ({
  overview,
  busy,
  onTriggerScenario,
  onNavigate,
}) => {
  const [selectedScenario, setSelectedScenario] = useState("db_connection_failure");
  const [selectedDrill, setSelectedDrill] = useState<string>("");

  if (!overview) {
    return (
      <div className="p-8 text-sm text-slate-500 dark:text-slate-400">
        Loading OpsSentinel telemetry overview...
      </div>
    );
  }

  const { kpis, infrastructure_health, recent_agent_activity, scenarios, failure_drills } =
    overview;

  const kpiCards = [
    { label: "Total Incidents", value: kpis.total_incidents, icon: Activity, accent: "text-sky-500" },
    { label: "Active Incidents", value: kpis.active_incidents, icon: AlertTriangle, accent: "text-amber-500" },
    { label: "Critical Open", value: kpis.critical_open, icon: ShieldAlert, accent: "text-red-500" },
    { label: "Pending Approvals", value: kpis.pending_approvals, icon: ShieldCheck, accent: "text-indigo-500" },
    { label: "Resolved", value: kpis.resolved_incidents, icon: CheckCircle2, accent: "text-emerald-500" },
    { label: "Memory Records", value: kpis.memory_entries, icon: Database, accent: "text-cyan-500" },
  ];

  return (
    <div className="space-y-6">
      {/* KPI Row */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4"
            >
              <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                <span>{c.label}</span>
                <Icon className={`w-4 h-4 ${c.accent}`} />
              </div>
              <div className="mt-2 text-2xl font-semibold tracking-tight">{c.value}</div>
            </div>
          );
        })}
      </div>

      {/* Incident & Failure Drill Launcher */}
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Zap className="w-4 h-4 text-amber-500" />
              Trigger Live Multi-Agent Investigation or Failure Drill
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Runs Orchestrator, Monitoring, Log Compaction, Metrics, RCA, and Remediation up to the mandatory Human Approval Gate.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Select Scenario"
              value={selectedScenario}
              onChange={(e) => setSelectedScenario(e.target.value)}
              className="rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            >
              {scenarios.map((s) => (
                <option key={s.key} value={s.key}>
                  {s.service_name} — {s.key.replace(/_/g, " ")}
                </option>
              ))}
            </select>
            <select
              aria-label="Select Failure Drill Mode"
              value={selectedDrill}
              onChange={(e) => setSelectedDrill(e.target.value)}
              className="rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
            >
              <option value="">Normal Investigation Mode</option>
              {failure_drills.map((d) => (
                <option key={d.key} value={d.key}>
                  {d.title}
                </option>
              ))}
            </select>
            <button
              disabled={busy}
              onClick={() => onTriggerScenario(selectedScenario, selectedDrill || null)}
              className="inline-flex items-center gap-2 rounded-md bg-sky-600 hover:bg-sky-500 disabled:opacity-50 px-4 py-2 text-sm font-medium text-white transition"
            >
              <Play className="w-4 h-4" />
              {busy ? "Investigating..." : "Trigger Incident"}
            </button>
          </div>
        </div>
      </div>

      {/* Infrastructure Health + Latency Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
            <Cpu className="w-4 h-4 text-sky-500" />
            Simulated Infrastructure Health
          </h3>
          <div className="space-y-3">
            {infrastructure_health.map((svc) => (
              <div
                key={svc.service}
                className="flex items-center justify-between rounded-md border border-slate-200 dark:border-slate-800 px-3 py-2.5 text-sm"
              >
                <div>
                  <div className="font-mono font-medium">{svc.service}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    Availability: {svc.availability_pct}% · Latency: {svc.latency_ms} ms · CPU: {svc.cpu_pct}%
                  </div>
                </div>
                <StatusBadge value={svc.status} />
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
          <h3 className="text-sm font-semibold mb-4">Service Latency Comparison (ms)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={infrastructure_health}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                <XAxis dataKey="service" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="latency_ms" fill="#0284c7" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Agent Activity */}
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold">Recent Multi-Agent Execution Activity</h3>
          <button
            onClick={() => onNavigate("investigation")}
            className="text-xs text-sky-600 dark:text-sky-400 hover:underline"
          >
            Open AI Investigation Timeline →
          </button>
        </div>
        {recent_agent_activity.length === 0 ? (
          <p className="text-xs text-slate-500 dark:text-slate-400 py-4">
            No agent runs yet. Trigger any scenario above to observe live multi-agent orchestration.
          </p>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {recent_agent_activity.map((act) => (
              <div key={act.id} className="py-2.5 flex items-start justify-between gap-4 text-xs">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onNavigate("investigation", act.incident_code)}
                      className="font-mono font-semibold text-sky-600 dark:text-sky-400 hover:underline"
                    >
                      {act.incident_code}
                    </button>
                    <span className="font-medium">{act.agent_name}</span>
                    <StatusBadge value={act.status} />
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{act.summary}</p>
                </div>
                <span className="font-mono text-slate-400 whitespace-nowrap">{act.duration_ms} ms</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
