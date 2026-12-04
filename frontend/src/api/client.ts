import type {
  CandidateListItem,
  CandidateResponse,
  HealthResponse,
  JobStatusResponse,
  MatchResponse,
  ResumeData,
  SampleInfo,
  SettingsPayload,
} from "./types";

export const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const err = (await response.json()) as { detail?: string };
      if (err.detail) {
        message = err.detail;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export interface CandidateFilterParams {
  skill?: string;
  min_years?: number;
  q?: string;
  verified?: boolean;
  sort_by?: "created_at" | "name" | "experience_years" | "ats_score";
  order?: "asc" | "desc";
}

export const apiClient = {
  getHealth: () => request<HealthResponse>("/health"),

  getSettings: () => request<SettingsPayload>("/settings"),

  updateSettings: (payload: SettingsPayload) =>
    request<SettingsPayload>("/settings", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  listSamples: () => request<SampleInfo[]>("/samples"),

  parseSample: (sampleName: string, force = false) =>
    request<JobStatusResponse>(
      `/samples/${encodeURIComponent(sampleName)}/parse?force=${force ? "true" : "false"}`,
      { method: "POST" },
    ),

  uploadResume: (file: File, force = false) => {
    const form = new FormData();
    form.append("file", file);
    return request<JobStatusResponse>(`/parse?force=${force ? "true" : "false"}`, {
      method: "POST",
      body: form,
    });
  },

  getJob: (jobId: string) => request<JobStatusResponse>(`/jobs/${encodeURIComponent(jobId)}`),

  listCandidates: (params: CandidateFilterParams = {}) => {
    const query = new URLSearchParams();
    if (params.skill) query.set("skill", params.skill);
    if (params.min_years !== undefined && params.min_years > 0) {
      query.set("min_years", String(params.min_years));
    }
    if (params.q) query.set("q", params.q);
    if (params.verified !== undefined) query.set("verified", String(params.verified));
    if (params.sort_by) query.set("sort_by", params.sort_by);
    if (params.order) query.set("order", params.order);
    const qs = query.toString();
    return request<CandidateListItem[]>(`/candidates${qs ? `?${qs}` : ""}`);
  },

  getCandidate: (id: string) => request<CandidateResponse>(`/candidates/${encodeURIComponent(id)}`),

  getCandidateFileUrl: (id: string) => `${API_BASE}/candidates/${encodeURIComponent(id)}/file`,

  getCandidateExportUrl: (id: string, format: "json" | "csv") =>
    `${API_BASE}/candidates/${encodeURIComponent(id)}/export?format=${format}`,

  updateCandidate: (id: string, parsed: ResumeData, verified = true) =>
    request<CandidateResponse>(`/candidates/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ parsed, verified }),
    }),

  deleteCandidate: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/candidates/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),

  deleteAllData: () =>
    request<{ deleted: boolean; count: number }>("/candidates", {
      method: "DELETE",
    }),

  matchCandidates: (candidateIds: string[], jdText: string) =>
    request<MatchResponse>("/match", {
      method: "POST",
      body: JSON.stringify({ candidate_ids: candidateIds, jd_text: jdText }),
    }),
};
