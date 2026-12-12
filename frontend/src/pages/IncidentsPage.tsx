import React, { useState } from "react";
import { Filter, Search, Terminal } from "lucide-react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from "recharts";
import type { IncidentDetail, IncidentSummary, PageKey } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  incidents: IncidentSummary[];
  selectedIncident: IncidentDetail | null;
  severityFilter: string;
  statusFilter: string;
  searchQuery: string;
  onSeverityChange: (v: string) => void;
  onStatusChange: (v: string) => void;
  onSearchChange: (v: string) => void;
  onSelectIncident: (code: string) => void;
  onNavigate: (page: PageKey, code?: string) => void;
}

export const IncidentsPage: React.FC<Props> = ({
  incidents,
  selectedIncident,
  severityFilter,
  statusFilter,
  searchQuery,
  onSeverityChange,
  onStatusChange,
  onSearchChange,
  onSelectIncident,
  onNavigate,
}) => {
  const [showRawLogs, setShowRawLogs] = useState(false);

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search incident ID, service, or title..."
            className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 pl-9 pr-3 py-1.5 text-sm"
          />
        </div>
        <div className="flex items-center gap-2 text-sm">
          <Filter className="w-4 h-4 text-slate-400" />
          <select
            aria-label="Filter Severity"
            value={severityFilter}
            onChange={(e) => onSeverityChange(e.target.value)}
            className="rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-sm"
          >
            <option value="ALL">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
          </select>
          <select
            aria-label="Filter Status"
            value={statusFilter}
            onChange={(e) => onStatusChange(e.target.value)}
            className="rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1.5 text-sm"
          >
            <option value="ALL">All Statuses</option>
            <option value="AWAITING_APPROVAL">AWAITING APPROVAL</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="ESCALATED">ESCALATED</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Incident List */}
        <div className="lg:col-span-5 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">
            Incidents ({incidents.length})
          </div>
          <div className="divide-y divide-slate-200 dark:divide-slate-800 max-h-[600px] overflow-y-auto">
            {incidents.length === 0 ? (
              <div className="p-6 text-xs text-slate-500">No matching incidents found.</div>
            ) : (
              incidents.map((inc) => {
                const active = selectedIncident?.incident_code === inc.incident_code;
                return (
                  <button
                    key={inc.incident_code}
                    onClick={() => onSelectIncident(inc.incident_code)}
                    className={`w-full text-left p-4 transition ${
                      active
                        ? "bg-sky-500/10 border-l-2 border-l-sky-500"
                        : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-sky-600 dark:text-sky-400">
                        {inc.incident_code}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <StatusBadge value={inc.severity} />
                        <StatusBadge value={inc.status} />
                      </div>
                    </div>
                    <div className="mt-1.5 text-sm font-medium">{inc.title}</div>
                    <div className="mt-1 text-xs text-slate-500 dark:text-slate-400 flex items-center justify-between">
                      <span className="font-mono">{inc.service_name}</span>
                      {inc.failure_drill_mode && (
                        <span className="text-orange-500 font-medium">
                          Drill: {inc.failure_drill_mode}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Incident Details, Metrics & Logs */}
        <div className="lg:col-span-7 space-y-5">
          {!selectedIncident ? (
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-sm text-slate-500">
              Select an incident from the list to inspect telemetry, compacted logs, and investigation controls.
            </div>
          ) : (
            <>
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-sky-500">{selectedIncident.incident_code}</div>
                    <h2 className="text-base font-semibold">{selectedIncident.title}</h2>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onNavigate("investigation", selectedIncident.incident_code)}
                      className="rounded-md border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      View AI Investigation
                    </button>
                    {selectedIncident.status === "AWAITING_APPROVAL" && (
                      <button
                        onClick={() => onNavigate("approvals", selectedIncident.incident_code)}
                        className="rounded-md bg-amber-600 hover:bg-amber-500 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        Go to Approval Gate
                      </button>
                    )}
                  </div>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-xs">
                  <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-2.5">
                    <div className="text-slate-500">Service</div>
                    <div className="font-mono font-semibold mt-0.5">{selectedIncident.service_name}</div>
                  </div>
                  <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-2.5">
                    <div className="text-slate-500">Latency</div>
                    <div className="font-mono font-semibold mt-0.5">
                      {selectedIncident.simulated_state.current_metrics.latency_ms} ms
                    </div>
                  </div>
                  <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-2.5">
                    <div className="text-slate-500">Error Rate</div>
                    <div className="font-mono font-semibold mt-0.5">
                      {selectedIncident.simulated_state.current_metrics.error_rate_pct}%
                    </div>
                  </div>
                  <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-2.5">
                    <div className="text-slate-500">Availability</div>
                    <div className="font-mono font-semibold mt-0.5">
                      {selectedIncident.simulated_state.current_metrics.availability_pct}%
                    </div>
                  </div>
                </div>
              </div>

              {/* Telemetry Time Series Chart */}
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
                <h3 className="text-sm font-semibold mb-3">Telemetry Anomaly Progression</h3>
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={selectedIncident.metrics_series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.25} />
                      <XAxis dataKey="timestamp" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Line type="monotone" dataKey="cpu_pct" name="CPU %" stroke="#38bdf8" dot={false} />
                      <Line type="monotone" dataKey="memory_pct" name="Mem %" stroke="#a855f7" dot={false} />
                      <Line type="monotone" dataKey="db_connections_pct" name="DB Pool %" stroke="#f59e0b" dot={false} />
                      <Line type="monotone" dataKey="error_rate_pct" name="Error %" stroke="#ef4444" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Logs: Context Engineering View */}
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div className="flex items-center gap-2">
                    <Terminal className="w-4 h-4 text-sky-500" />
                    <h3 className="text-sm font-semibold">
                      {showRawLogs ? "Raw Telemetry Logs" : "Context-Compacted Log Signatures"}
                    </h3>
                    {selectedIncident.compacted_logs && (
                      <span className="text-xs px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-500 font-mono">
                        {selectedIncident.compacted_logs.token_reduction_pct}% context reduction (
                        {selectedIncident.compacted_logs.raw_line_count} →{" "}
                        {selectedIncident.compacted_logs.compacted_line_count} lines)
                      </span>
                    )}
                  </div>
                  <button
                    onClick={() => setShowRawLogs((v) => !v)}
                    className="text-xs text-sky-600 dark:text-sky-400 hover:underline"
                  >
                    {showRawLogs ? "Show Compacted Signatures" : "Inspect Raw Logs (140 lines)"}
                  </button>
                </div>

                {showRawLogs ? (
                  <pre className="max-h-56 overflow-y-auto rounded bg-slate-950 text-slate-200 p-3 text-xs font-mono leading-relaxed">
                    {selectedIncident.raw_logs.slice(0, 60).join("\n")}
                    {selectedIncident.raw_logs.length > 60
                      ? `\n... (${selectedIncident.raw_logs.length - 60} more lines)`
                      : ""}
                  </pre>
                ) : (
                  <div className="space-y-2 text-xs">
                    {(selectedIncident.compacted_logs?.top_error_signatures || []).length === 0 ? (
                      <div className="text-orange-500">
                        Compacted logs unavailable (degraded mode / logs_mcp timeout).
                      </div>
                    ) : (
                      selectedIncident.compacted_logs.top_error_signatures.map((sig, i) => (
                        <div
                          key={i}
                          className="flex items-center justify-between gap-3 rounded bg-slate-50 dark:bg-slate-800/70 px-3 py-2 font-mono"
                        >
                          <span className="text-red-500 dark:text-red-400">{sig.signature}</span>
                          <span className="shrink-0 rounded bg-red-500/15 px-2 py-0.5 text-red-500">
                            ×{sig.count}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
