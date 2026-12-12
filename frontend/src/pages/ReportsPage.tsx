import React, { useState } from "react";
import { Download, FileText, ShieldCheck } from "lucide-react";
import type { IncidentDetail, ReportItem } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  reports: ReportItem[];
  selectedIncident: IncidentDetail | null;
  onSelectIncident: (code: string) => void;
}

export const ReportsPage: React.FC<Props> = ({
  reports,
  selectedIncident,
  onSelectIncident,
}) => {
  const [activeCode, setActiveCode] = useState<string>("");

  const current =
    reports.find((r) => r.incident_code === (activeCode || selectedIncident?.incident_code)) ||
    reports[0] ||
    null;

  const downloadMarkdown = (r: ReportItem) => {
    const blob = new Blob([r.report_markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${r.incident_code}_report.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <FileText className="w-5 h-5 text-emerald-500" />
          <div>
            <h2 className="text-sm font-semibold">Actionable Incident Reports (&lt;2 Minute Review)</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Concise executive summaries linking root cause, human approval audit, and sandboxed verification proof.
            </p>
          </div>
        </div>
      </div>

      {reports.length === 0 ? (
        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-xs text-slate-500">
          No finalized reports yet. Approve, reject, or trigger a conflict escalation to generate a report.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 divide-y divide-slate-200 dark:divide-slate-800">
            {reports.map((r) => (
              <button
                key={r.id}
                onClick={() => {
                  setActiveCode(r.incident_code);
                  onSelectIncident(r.incident_code);
                }}
                className={`w-full text-left p-4 transition ${
                  current?.incident_code === r.incident_code
                    ? "bg-sky-500/10 border-l-2 border-l-sky-500"
                    : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-sky-500">{r.incident_code}</span>
                  <StatusBadge value={r.status || "RESOLVED"} />
                </div>
                <div className="mt-1 text-sm font-medium">{r.title}</div>
                <div className="mt-1 text-xs text-slate-400">MTTR: {r.mttr_seconds}s</div>
              </button>
            ))}
          </div>

          {current && (
            <div className="lg:col-span-8 space-y-5">
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="font-mono text-xs text-sky-500">{current.incident_code}</div>
                    <h3 className="text-lg font-semibold">{current.title}</h3>
                  </div>
                  <button
                    onClick={() => downloadMarkdown(current)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 dark:border-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Export Markdown
                  </button>
                </div>

                <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-3 text-xs space-y-1">
                  <div className="font-semibold text-slate-500">Executive Summary</div>
                  <div>{current.executive_summary}</div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="rounded border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                    <div className="font-semibold text-slate-500">Actions & Human Decision</div>
                    <div>{current.action_summary}</div>
                  </div>
                  <div className="rounded border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                    <div className="font-semibold text-slate-500">Sandboxed Verification Outcome</div>
                    <div>{current.verification_summary}</div>
                  </div>
                </div>

                {selectedIncident &&
                  selectedIncident.incident_code === current.incident_code &&
                  selectedIncident.verifications.length > 0 && (
                    <div className="rounded border border-slate-200 dark:border-slate-800 p-4 space-y-2">
                      <div className="text-xs font-semibold flex items-center gap-1.5">
                        <ShieldCheck className="w-4 h-4 text-emerald-500" />
                        Sandbox Verification Assertions (Exit Code{" "}
                        {selectedIncident.verifications[0].sandbox_exit_code})
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs font-mono">
                        {(selectedIncident.verifications[0].sandbox_output.checks || []).map(
                          (chk, i) => (
                            <div
                              key={i}
                              className={`rounded px-2.5 py-1.5 border ${
                                chk.ok
                                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-500"
                                  : "border-red-500/30 bg-red-500/10 text-red-500"
                              }`}
                            >
                              {chk.metric}: {chk.value} (rule {chk.rule}) → {chk.ok ? "PASS" : "FAIL"}
                            </div>
                          )
                        )}
                      </div>
                    </div>
                  )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
