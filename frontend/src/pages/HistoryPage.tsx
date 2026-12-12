import React from "react";
import { Database, Search } from "lucide-react";
import type { MemoryEntry } from "../types";
import { StatusBadge } from "../components/StatusBadge";

interface Props {
  memory: MemoryEntry[];
  query: string;
  onQueryChange: (q: string) => void;
}

export const HistoryPage: React.FC<Props> = ({ memory, query, onQueryChange }) => {
  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Database className="w-5 h-5 text-cyan-500" />
          <div>
            <h2 className="text-sm font-semibold">Persistent Incident Memory Store</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Cross-run memory queried by Monitoring & RCA Agents to surface past fixes and avoid previously failed remediations.
            </p>
          </div>
        </div>
        <div className="relative w-72">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Filter service, root cause, action..."
            className="w-full rounded-md border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 pl-9 pr-3 py-1.5 text-xs"
          />
        </div>
      </div>

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        {memory.length === 0 ? (
          <div className="p-8 text-xs text-slate-500">
            No memory records stored yet. Complete or reject an incident investigation to populate persistent memory.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500">
                <tr>
                  <th className="p-3">Incident</th>
                  <th className="p-3">Service</th>
                  <th className="p-3">Root Cause</th>
                  <th className="p-3">Recommended Action</th>
                  <th className="p-3">Human Decision</th>
                  <th className="p-3">Verification</th>
                  <th className="p-3">Cross-Run Lesson</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {memory.map((m, i) => (
                  <tr key={m.id || i}>
                    <td className="p-3 font-mono font-semibold text-sky-500">{m.incident_code}</td>
                    <td className="p-3 font-mono">{m.service_name}</td>
                    <td className="p-3 max-w-xs">{m.root_cause}</td>
                    <td className="p-3 font-mono">{m.recommended_action}</td>
                    <td className="p-3">
                      <StatusBadge value={m.human_decision} />
                    </td>
                    <td className="p-3">
                      {m.verification_passed === null ? (
                        <span className="text-slate-400">N/A</span>
                      ) : m.verification_passed ? (
                        <StatusBadge value="RESOLVED" />
                      ) : (
                        <StatusBadge value="FAILED" />
                      )}
                    </td>
                    <td className="p-3 max-w-sm text-slate-600 dark:text-slate-300">
                      {m.lesson_summary}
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
