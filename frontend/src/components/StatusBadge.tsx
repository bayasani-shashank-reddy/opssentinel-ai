import React from "react";

const BADGE_STYLES: Record<string, string> = {
  CRITICAL: "bg-red-500/15 text-red-600 dark:text-red-400 border-red-500/30",
  HIGH: "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30",
  MEDIUM: "bg-sky-500/15 text-sky-600 dark:text-sky-400 border-sky-500/30",
  RESOLVED: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
  HEALTHY: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
  COMPLETED: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
  APPROVED: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30",
  AWAITING_APPROVAL: "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30",
  PENDING: "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30",
  DEGRADED: "bg-orange-500/15 text-orange-600 dark:text-orange-400 border-orange-500/30",
  WARNING: "bg-orange-500/15 text-orange-600 dark:text-orange-400 border-orange-500/30",
  ESCALATED: "bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30",
  FAILED: "bg-red-500/15 text-red-600 dark:text-red-400 border-red-500/30",
  REJECTED: "bg-red-500/15 text-red-600 dark:text-red-400 border-red-500/30",
  BLOCKED_FOR_ESCALATION: "bg-rose-500/15 text-rose-600 dark:text-rose-400 border-rose-500/30",
  MODIFICATION_REQUESTED: "bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 border-indigo-500/30",
};

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const cls =
    BADGE_STYLES[value.toUpperCase()] ||
    "bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${cls}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
};
