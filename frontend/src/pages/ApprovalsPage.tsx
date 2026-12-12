import React, { useState } from "react";
import { CheckCircle2, Edit3, ShieldCheck, XCircle } from "lucide-react";
import type { ApprovalItem, PageKey } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  approvals: ApprovalItem[];
  busy: boolean;
  onDecision: (
    incidentCode: string,
    decision: "APPROVE" | "REJECT" | "REQUEST_MODIFICATION",
    operatorName: string,
    operatorNote: string
  ) => Promise<void>;
  onNavigate: (page: PageKey, code?: string) => void;
}

export const ApprovalsPage: React.FC<Props> = ({
  approvals,
  busy,
  onDecision,
  onNavigate,
}) => {
  const [operatorName, setOperatorName] = useState("sre-lead@aavishpa");
  const [notes, setNotes] = useState<Record<number, string>>({});

  const pending = approvals.filter((a) => a.status === "PENDING");
  const decided = approvals.filter((a) => a.status !== "PENDING");

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <ShieldCheck className="w-5 h-5 text-amber-500" />
          <div>
            <h2 className="text-sm font-semibold">Human-in-the-Loop Approval Gate</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Compulsory pause point before any mutating infrastructure tool executes. Approving triggers simulated execution and Sandboxed Verification.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-slate-500">Operator ID:</span>
          <input
            type="text"
            value={operatorName}
            onChange={(e) => setOperatorName(e.target.value)}
            className="rounded border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 font-mono"
          />
        </div>
      </div>

      {/* Pending Approvals */}
      <div className="space-y-4">
        <h3 className="text-sm font-semibold">Pending Approvals ({pending.length})</h3>
        {pending.length === 0 ? (
          <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 text-xs text-slate-500">
            No pending remediation approvals. Trigger an incident on Overview to queue an approval request.
          </div>
        ) : (
          pending.map((item) => {
            const note = notes[item.id] ?? "";
            return (
              <div
                key={item.id}
                className="rounded-lg border border-amber-500/40 bg-white dark:bg-slate-900 p-5 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => onNavigate("investigation", item.incident_code)}
                        className="font-mono text-xs font-semibold text-sky-500 hover:underline"
                      >
                        {item.incident_code}
                      </button>
                      <StatusBadge value={item.severity || "HIGH"} />
                      <StatusBadge value={item.risk_level} />
                      {item.confidence !== null && (
                        <span className="text-xs font-mono text-slate-400">
                          RCA Confidence: {(item.confidence * 100).toFixed(0)}%
                        </span>
                      )}
                    </div>
                    <h4 className="text-base font-semibold mt-1">{item.incident_title}</h4>
                  </div>
                  <StatusBadge value={item.status} />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-3 space-y-1.5">
                    <div className="font-semibold text-slate-500">Probable Root Cause</div>
                    <div>{item.root_cause}</div>
                    <div className="font-semibold text-slate-500 pt-2">Proposed Command</div>
                    <code className="block rounded bg-slate-950 text-emerald-400 px-2.5 py-1.5 font-mono">
                      {item.action_command}
                    </code>
                  </div>

                  <div className="rounded bg-slate-50 dark:bg-slate-800/60 p-3 space-y-1.5">
                    <div className="font-semibold text-slate-500">Blast Radius & Risk</div>
                    <div>{item.blast_radius}</div>
                    <div className="font-semibold text-slate-500 pt-2">Expected Outcome</div>
                    <div>{item.expected_outcome}</div>
                    <div className="font-semibold text-slate-500 pt-2">Rollback Plan</div>
                    <div className="text-slate-500 dark:text-slate-400">{item.rollback_plan}</div>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <input
                    type="text"
                    value={note}
                    onChange={(e) => setNotes((p) => ({ ...p, [item.id]: e.target.value }))}
                    placeholder="Optional operator note or modification guidance (e.g., 'restart full pool')..."
                    className="flex-1 rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-xs"
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      disabled={busy}
                      onClick={() =>
                        onDecision(item.incident_code, "APPROVE", operatorName, note || "Approved by operator")
                      }
                      className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 px-3.5 py-2 text-xs font-medium text-white"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Approve & Verify
                    </button>
                    <button
                      disabled={busy}
                      onClick={() =>
                        onDecision(
                          item.incident_code,
                          "REQUEST_MODIFICATION",
                          operatorName,
                          note || "Use rolling pool restart instead"
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-3.5 py-2 text-xs font-medium text-white"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                      Request Modification
                    </button>
                    <button
                      disabled={busy}
                      onClick={() =>
                        onDecision(item.incident_code, "REJECT", operatorName, note || "Rejected by operator")
                      }
                      className="inline-flex items-center gap-1.5 rounded-md bg-red-600 hover:bg-red-500 disabled:opacity-50 px-3.5 py-2 text-xs font-medium text-white"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </button>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Audit Log */}
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
        <h3 className="text-sm font-semibold mb-3">Approval Audit History ({decided.length})</h3>
        {decided.length === 0 ? (
          <p className="text-xs text-slate-500">No recorded operator decisions yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500">
                  <th className="py-2 pr-3">Incident</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Decision</th>
                  <th className="py-2 pr-3">Operator</th>
                  <th className="py-2 pr-3">Note</th>
                  <th className="py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {decided.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2 pr-3 font-mono text-sky-500">{d.incident_code}</td>
                    <td className="py-2 pr-3 font-mono">{d.action_name}</td>
                    <td className="py-2 pr-3">
                      <StatusBadge value={d.status} />
                    </td>
                    <td className="py-2 pr-3 font-mono">{d.operator_name}</td>
                    <td className="py-2 pr-3 text-slate-500">{d.operator_note || "—"}</td>
                    <td className="py-2 font-mono text-slate-400">
                      {d.decided_at ? new Date(d.decided_at).toLocaleString() : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
