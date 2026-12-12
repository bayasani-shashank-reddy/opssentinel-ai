import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bot,
  Database,
  FileText,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { api } from "./api";
import type {
  ApprovalItem,
  IncidentDetail,
  IncidentSummary,
  MemoryEntry,
  OverviewResponse,
  PageKey,
  ReportItem,
  TrueForgeManifest,
} from "./types";
import { OverviewPage } from "./pages/OverviewPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { InvestigationPage } from "./pages/InvestigationPage";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { HistoryPage } from "./pages/HistoryPage";
import { ReportsPage } from "./pages/ReportsPage";

export function App() {
  const [dark, setDark] = useState(true);
  const [page, setPage] = useState<PageKey>("overview");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [incidents, setIncidents] = useState<IncidentSummary[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<IncidentDetail | null>(null);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [memory, setMemory] = useState<MemoryEntry[]>([]);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [manifest, setManifest] = useState<TrueForgeManifest | null>(null);

  const [severityFilter, setSeverityFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [memoryQuery, setMemoryQuery] = useState("");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  const refreshAll = useCallback(
    async (focusCode?: string) => {
      try {
        const [ov, incList, appList, memList, repList, tf] = await Promise.all([
          api.overview(),
          api.listIncidents({
            severity: severityFilter,
            status: statusFilter,
            q: searchQuery,
          }),
          api.listApprovals("ALL"),
          api.listMemory(memoryQuery),
          api.listReports(),
          api.trueforgeManifest(),
        ]);
        setOverview(ov);
        setIncidents(incList);
        setApprovals(appList);
        setMemory(memList);
        setReports(repList);
        setManifest(tf);

        const targetCode = focusCode || selectedIncident?.incident_code || incList[0]?.incident_code;
        if (targetCode) {
          const detail = await api.getIncident(targetCode);
          setSelectedIncident(detail);
        }
        setErrorMsg(null);
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to connect to OpsSentinel API");
      }
    },
    [severityFilter, statusFilter, searchQuery, memoryQuery, selectedIncident?.incident_code]
  );

  useEffect(() => {
    void refreshAll();
  }, [severityFilter, statusFilter, searchQuery, memoryQuery]);

  const handleSelectIncident = async (code: string) => {
    if (!code) return;
    try {
      const detail = await api.getIncident(code);
      setSelectedIncident(detail);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load incident");
    }
  };

  const handleNavigate = (nextPage: PageKey, incidentCode?: string) => {
    setPage(nextPage);
    if (incidentCode) {
      void handleSelectIncident(incidentCode);
    }
  };

  const handleTriggerScenario = async (scenarioKey: string, failureDrillMode: string | null) => {
    setBusy(true);
    try {
      const created = await api.createIncident({
        scenario_key: scenarioKey,
        failure_drill_mode: failureDrillMode,
      });
      setSelectedIncident(created);
      await refreshAll(created.incident_code);
      setPage("investigation");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to trigger incident");
    } finally {
      setBusy(false);
    }
  };

  const handleDecision = async (
    incidentCode: string,
    decision: "APPROVE" | "REJECT" | "REQUEST_MODIFICATION",
    operatorName: string,
    operatorNote: string
  ) => {
    setBusy(true);
    try {
      const updated = await api.submitDecision(incidentCode, {
        decision,
        operator_name: operatorName,
        operator_note: operatorNote,
      });
      setSelectedIncident(updated);
      await refreshAll(updated.incident_code);
      if (decision === "APPROVE") {
        setPage("reports");
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Decision submission failed");
    } finally {
      setBusy(false);
    }
  };

  const pendingCount = overview?.kpis.pending_approvals ?? 0;

  const navItems: { key: PageKey; label: string; icon: React.ComponentType<{ className?: string }>; badge?: number }[] = [
    { key: "overview", label: "Overview", icon: Activity },
    { key: "incidents", label: "Incidents", icon: AlertTriangle },
    { key: "investigation", label: "AI Investigation", icon: Bot },
    { key: "approvals", label: "Approval Centre", icon: ShieldCheck, badge: pendingCount },
    { key: "history", label: "Incident History", icon: Database },
    { key: "reports", label: "Reports", icon: FileText },
  ];

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      <aside className="w-full md:w-64 shrink-0 border-b md:border-b-0 md:border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col justify-between">
        <div>
          <div className="p-5 border-b border-slate-200 dark:border-slate-800">
            <div className="flex items-center justify-between">
              <span className="text-base font-bold tracking-tight">OpsSentinel AI</span>
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-500">
                AAVISHPA
              </span>
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
              Detect · Investigate · Recommend · Verify
            </p>
          </div>
          <nav className="p-3 flex md:flex-col gap-1 overflow-x-auto">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = page === item.key;
              return (
                <button
                  key={item.key}
                  onClick={() => setPage(item.key)}
                  className={`flex items-center justify-between gap-2 rounded-md px-3 py-2 text-xs font-medium transition whitespace-nowrap ${
                    active
                      ? "bg-sky-600 text-white"
                      : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </span>
                  {item.badge !== undefined && item.badge > 0 && (
                    <span className="rounded-full bg-amber-500 text-slate-950 font-bold px-1.5 py-0.2 text-[10px]">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="hidden md:block p-4 border-t border-slate-200 dark:border-slate-800 text-[11px] text-slate-500 dark:text-slate-400 space-y-1">
          <div>Code Relay 5.0 · IIT Bhubaneswar</div>
          <div>Web2: Agentic AI & Automation</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-6 flex items-center justify-between">
          <div className="text-sm font-semibold capitalize">{page.replace("_", " ")}</div>
          <div className="flex items-center gap-3">
            <span className="text-xs font-mono text-emerald-500 flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-emerald-500" />
              API Connected
            </span>
            <button
              aria-label="Toggle Theme"
              onClick={() => setDark((d) => !d)}
              className="rounded-md border border-slate-200 dark:border-slate-700 p-1.5 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-6 max-w-7xl w-full mx-auto">
          {errorMsg && (
            <div className="mb-4 rounded-md border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs text-red-500">
              {errorMsg}
            </div>
          )}

          {page === "overview" && (
            <OverviewPage
              overview={overview}
              busy={busy}
              onTriggerScenario={handleTriggerScenario}
              onNavigate={handleNavigate}
            />
          )}
          {page === "incidents" && (
            <IncidentsPage
              incidents={incidents}
              selectedIncident={selectedIncident}
              severityFilter={severityFilter}
              statusFilter={statusFilter}
              searchQuery={searchQuery}
              onSeverityChange={setSeverityFilter}
              onStatusChange={setStatusFilter}
              onSearchChange={setSearchQuery}
              onSelectIncident={handleSelectIncident}
              onNavigate={handleNavigate}
            />
          )}
          {page === "investigation" && (
            <InvestigationPage
              incidents={incidents}
              selectedIncident={selectedIncident}
              manifest={manifest}
              onSelectIncident={handleSelectIncident}
              onNavigate={handleNavigate}
            />
          )}
          {page === "approvals" && (
            <ApprovalsPage
              approvals={approvals}
              busy={busy}
              onDecision={handleDecision}
              onNavigate={handleNavigate}
            />
          )}
          {page === "history" && (
            <HistoryPage memory={memory} query={memoryQuery} onQueryChange={setMemoryQuery} />
          )}
          {page === "reports" && (
            <ReportsPage
              reports={reports}
              selectedIncident={selectedIncident}
              onSelectIncident={handleSelectIncident}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
