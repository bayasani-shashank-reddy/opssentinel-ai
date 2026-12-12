import React from "react";
import { AlertCircle, Bot, Brain, Cpu, Layers, Wrench } from "lucide-react";
import type { IncidentDetail, IncidentSummary, PageKey, TrueForgeManifest } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  incidents: IncidentSummary[];
  selectedIncident: IncidentDetail | null;
  manifest: TrueForgeManifest | null;
  onSelectIncident: (code: string) => void;
  onNavigate: (page: PageKey, code?: string) => void;
}

export const InvestigationPage: React.FC<Props> = ({
  incidents,
  selectedIncident,
  manifest,
  onSelectIncident,
  onNavigate,
}) => {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
        <div className="flex items-center gap-3">
          <Bot className="w-5 h-5 text-sky-500" />
          <div>
            <h2 className="text-sm font-semibold">Multi-Agent Investigation & Root Cause Synthesis</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Inspect agent handoffs, tool calls, retries, conflicting-signal gates, and TrueForge runtime layers.
            </p>
          </div>
        </div>
        <select
          aria-label="Choose Incident to Inspect"
          value={selectedIncident?.incident_code || ""}
          onChange={(e) => onSelectIncident(e.target.value)}
          className="rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-1.5 text-sm"
        >
          {incidents.length === 0 && <option value="">No incidents yet</option>}
          {incidents.map((i) => (
            <option key={i.incident_code} value={i.incident_code}>
              {i.incident_code} — {i.service_name} ({i.status})
            </option>
          ))}
        </select>
      </div>

      {!selectedIncident ? (
        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-sm text-slate-500">
          Trigger an incident on the Overview page to inspect its multi-agent execution trace.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Execution Timeline */}
          <div className="lg:col-span-7 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
              <Layers className="w-4 h-4 text-sky-500" />
              Agent Execution Timeline ({selectedIncident.agent_steps.length} Steps)
            </h3>
            <div className="space-y-4">
              {selectedIncident.agent_steps.map((step) => (
                <div
                  key={step.id}
                  className="relative pl-6 border-l-2 border-slate-200 dark:border-slate-700"
                >
                  <span className="absolute -left-[7px] top-1.5 w-3 h-3 rounded-full bg-sky-500" />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono text-slate-400">#{step.step_order}</span>
                      <span className="text-sm font-semibold">{step.agent_name}</span>
                      <StatusBadge value={step.status} />
                      {step.retry_count > 0 && (
                        <span className="text-xs px-1.5 py-0.5 rounded bg-orange-500/15 text-orange-500">
                          retries: {step.retry_count}
                        </span>
                      )}
                    </div>
                    <span className="text-xs font-mono text-slate-400">{step.duration_ms} ms</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{step.summary}</p>
                  {step.tool_calls.length > 0 && (
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {step.tool_calls.map((t, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1 rounded bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] font-mono text-slate-600 dark:text-slate-300"
                        >
                          <Wrench className="w-3 h-3 text-sky-500" />
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                  {step.error_message && (
                    <div className="mt-1.5 text-xs text-orange-500 flex items-center gap-1">
                      <AlertCircle className="w-3.5 h-3.5" />
                      {step.error_message}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Root Cause Analysis + Evidence */}
          <div className="lg:col-span-5 space-y-5">
            {selectedIncident.rca_report && (
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold flex items-center gap-2">
                    <Brain className="w-4 h-4 text-indigo-500" />
                    Root Cause Analysis
                  </h3>
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-500">
                    Confidence: {(selectedIncident.rca_report.confidence * 100).toFixed(0)}%
                  </span>
                </div>

                <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                  <div
                    className={`h-full ${
                      selectedIncident.rca_report.confidence >= 0.75
                        ? "bg-emerald-500"
                        : selectedIncident.rca_report.confidence >= 0.6
                        ? "bg-amber-500"
                        : "bg-red-500"
                    }`}
                    style={{ width: `${selectedIncident.rca_report.confidence * 100}%` }}
                  />
                </div>

                <div className="text-sm font-medium">{selectedIncident.rca_report.root_cause}</div>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {selectedIncident.rca_report.confidence_explanation}
                </p>

                {selectedIncident.rca_report.conflicting_signals.length > 0 && (
                  <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-500 space-y-1">
                    <div className="font-semibold">Conflicting Signals Detected (Automation Blocked)</div>
                    {selectedIncident.rca_report.conflicting_signals.map((c, idx) => (
                      <div key={idx}>• {c}</div>
                    ))}
                  </div>
                )}

                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                    Supporting Evidence
                  </div>
                  <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                    {selectedIncident.rca_report.evidence.map((e, idx) => (
                      <li key={idx} className="rounded bg-slate-50 dark:bg-slate-800/60 p-2">
                        {e}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-400">
                  <span>Model: {selectedIncident.rca_report.model_used}</span>
                  {selectedIncident.status === "AWAITING_APPROVAL" && (
                    <button
                      onClick={() => onNavigate("approvals", selectedIncident.incident_code)}
                      className="text-amber-500 font-semibold hover:underline"
                    >
                      Review Pending Approval →
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* TrueForge Stack Inspector */}
            {manifest && (
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
                <h3 className="text-sm font-semibold flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-sky-500" />
                  TrueForge Capability & Skill Runtime
                </h3>
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  Model: <span className="font-mono">{manifest.model_routing.model}</span> (
                  {manifest.model_routing.configured ? "Live Gemini Key" : "Deterministic Fallback"})
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  {manifest.capabilities_used.map((cap) => (
                    <div
                      key={cap.id}
                      className="rounded border border-slate-200 dark:border-slate-800 p-2"
                    >
                      <div className="font-semibold">{cap.name}</div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{cap.where_used}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
