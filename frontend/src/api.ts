import type {
  ApprovalItem,
  IncidentDetail,
  IncidentSummary,
  MemoryEntry,
  OverviewResponse,
  ReportItem,
  TrueForgeManifest,
} from "./types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errBody.detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; service: string }>("/health"),
  overview: () => request<OverviewResponse>("/overview"),
  listIncidents: (params?: { severity?: string; status?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.status) qs.set("status", params.status);
    if (params?.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<IncidentSummary[]>(`/incidents${suffix}`);
  },
  getIncident: (code: string) => request<IncidentDetail>(`/incidents/${code}`),
  createIncident: (body: {
    scenario_key: string;
    failure_drill_mode?: string | null;
  }) =>
    request<IncidentDetail>("/incidents", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listApprovals: (status?: string) =>
    request<ApprovalItem[]>(`/approvals${status ? `?status=${status}` : ""}`),
  submitDecision: (
    code: string,
    body: {
      decision: "APPROVE" | "REJECT" | "REQUEST_MODIFICATION";
      operator_name: string;
      operator_note: string;
    }
  ) =>
    request<IncidentDetail>(`/incidents/${code}/decision`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listMemory: (q?: string) =>
    request<MemoryEntry[]>(`/memory${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  listReports: () => request<ReportItem[]>("/reports"),
  trueforgeManifest: () => request<TrueForgeManifest>("/trueforge/manifest"),
};
