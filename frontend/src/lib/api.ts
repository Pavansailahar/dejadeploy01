import type {
  HealthResponse,
  IncidentItem,
  MemoryStatsResponse,
  MentalModelItem,
  PRDetailResponse,
  PullRequest,
  RiskReport,
  ServiceInfo,
} from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const ADMIN_TOKEN = process.env.NEXT_PUBLIC_ADMIN_TOKEN || "";

function authHeaders(): Record<string, string> {
  return ADMIN_TOKEN ? { "X-DejaDeploy-Token": ADMIN_TOKEN } : {};
}

async function apiJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const fetchHealth = () => apiJson<HealthResponse>("/health");
export const fetchPRs = () => apiJson<PullRequest[]>("/prs");
export const fetchPR = (prNumber: number) => apiJson<PRDetailResponse>(`/prs/${prNumber}`);

export const analyzePR = (prNumber: number, memoryEnabled: boolean) =>
  apiJson<RiskReport>(`/prs/${prNumber}/analyze`, {
    method: "POST",
    body: JSON.stringify({ memory_enabled: memoryEnabled }),
  });

export const submitFeedback = (
  analysisId: number,
  payload: { warning_id: string; verdict: "relevant" | "not_relevant"; reason: string; reviewer: string }
) =>
  apiJson<{ status: string; feedback_id: number; retained_to_hindsight: boolean }>(
    `/analyses/${analysisId}/feedback`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );

export const fetchIncidents = () => apiJson<IncidentItem[]>("/incidents");
export const submitIncident = (markdown: string) =>
  apiJson<{ incident: IncidentItem; extracted_facts: string; retained_to_hindsight: boolean }>("/incidents", {
    method: "POST",
    body: JSON.stringify({ markdown }),
  });

export const fetchServices = () => apiJson<ServiceInfo[]>("/services");
export const fetchMemoryStats = () => apiJson<MemoryStatsResponse>("/memory/stats");

export const fetchMemories = (params: { bank?: string; type?: string; q?: string }) => {
  const qs = new URLSearchParams();
  if (params.bank) qs.set("bank", params.bank);
  if (params.type) qs.set("type", params.type);
  if (params.q) qs.set("q", params.q);
  return apiJson<{ status: string; banks: string[]; total: number; items: Record<string, unknown>[] }>(
    `/memory/list?${qs.toString()}`
  );
};

export const fetchMentalModels = (service: string) =>
  apiJson<{
    service: string;
    mental_models: MentalModelItem[];
    incidents_over_time: { month: string; incidents: number }[];
  }>(`/memory/mental-models/${encodeURIComponent(service)}`);

export const refreshMentalModels = () =>
  apiJson<{ services: number; refreshed: number }>("/memory/mental-models/refresh", { method: "POST" });

export const resetDemo = () =>
  apiJson<{ status: string; sqlite_cleared: boolean; hindsight_ok: boolean }>("/demo/reset", {
    method: "POST",
  });

export const getReplaySSEUrl = () =>
  `${API_BASE}/demo/replay${ADMIN_TOKEN ? `?token=${encodeURIComponent(ADMIN_TOKEN)}` : ""}`;
