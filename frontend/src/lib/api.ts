export const API_BASE = "";

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("aptivox_token") || localStorage.getItem("skilltest_token");
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const token = getToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorDetail = "An unexpected error occurred";
    try {
      const data = await response.json();
      errorDetail = data.detail || data.message || JSON.stringify(data);
    } catch {
      errorDetail = `${response.status} ${response.statusText}`;
    }
    throw new Error(errorDetail);
  }

  // Handle empty or blob responses
  const contentType = response.headers.get("content-type");
  if (contentType && contentType.includes("application/json")) {
    return response.json();
  }
  return response as unknown as T;
}

export const api = {
  auth: {
    sendOtp: (email: string) =>
      request<{ status: string; message: string; dev_otp?: string }>("/api/auth/send-otp", {
        method: "POST",
        body: JSON.stringify({ email }),
      }),
    verifyOtp: (email: string, code: string) =>
      request<{ access_token: string; token_type: string; user: any }>("/api/auth/verify-otp", {
        method: "POST",
        body: JSON.stringify({ email, code }),
      }),
    register: (first_name: string, last_name: string, email: string, phone: string) =>
      request<{ message: string; verify_token?: string }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ first_name, last_name, email, phone }),
      }),
    verifyEmail: (token: string) =>
      request<{ message: string }>("/api/auth/verify-email?token=" + encodeURIComponent(token)),
    onboarding: (skills: string[]) =>
      request<{ status: string; user: any }>("/api/auth/onboarding", {
        method: "POST",
        body: JSON.stringify({ skills }),
      }),
    me: () => request<any>("/api/auth/me"),
  },

  candidate: {
    getDashboard: () => request<any>("/api/candidate/dashboard"),
    updateSkills: (skills: string[]) =>
      request<any>("/api/candidate/skills", {
        method: "PUT",
        body: JSON.stringify({ skills }),
      }),
  },

  sessions: {
    start: (params: { assignment_id?: string; challenge_id?: string; language?: string }) =>
      request<any>("/api/sessions/start", {
        method: "POST",
        body: JSON.stringify(params),
      }),
    get: (sessionId: string) => request<any>(`/api/sessions/${sessionId}`),
    activate: (sessionId: string) =>
      request<any>(`/api/sessions/${sessionId}/activate`, { method: "POST" }),
    autosave: (sessionId: string, data: { code: string; language?: string; draft_chat?: string; split_ratio?: number }) =>
      request<any>(`/api/sessions/${sessionId}/autosave`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
    runTests: (sessionId: string, data: { code?: string; language?: string }) =>
      request<any>(`/api/sessions/${sessionId}/run-tests`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
    submit: (sessionId: string) =>
      request<any>(`/api/sessions/${sessionId}/submit`, { method: "POST" }),
    getReport: (sessionId: string) => request<any>(`/api/sessions/${sessionId}/report`),
  },

  ai: {
    estimate: (sessionId: string, prompt: string) =>
      request<any>(`/api/sessions/${sessionId}/estimate-prompt`, {
        method: "POST",
        body: JSON.stringify({ prompt }),
      }),
    prompt: (sessionId: string, data: { prompt: string; code?: string; language?: string }) =>
      request<any>(`/api/sessions/${sessionId}/prompt`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },

  proctor: {
    event: (
      sessionId: string,
      data: { event_type: string; details?: any; snapshot_data?: string; timestamp_offset_seconds?: number }
    ) =>
      request<any>(`/api/sessions/${sessionId}/proctor-events`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
    uploadChunk: (sessionId: string, formData: FormData) =>
      request<any>(`/api/sessions/${sessionId}/recording-chunk`, {
        method: "POST",
        body: formData,
      }),
  },

  reviewer: {
    getSessions: () => request<any>("/api/reviewer/sessions"),
    getSession: (sessionId: string) => request<any>(`/api/reviewer/sessions/${sessionId}`),
    overrideScore: (sessionId: string, data: { component: string; score: number; reason: string }) =>
      request<any>(`/api/reviewer/sessions/${sessionId}/override`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
    exportUrl: () => `${API_BASE}/api/reviewer/export.xlsx`,
  },

  admin: {
    getOverview: () => request<any>("/api/admin/overview"),
    createReviewer: (data: { first_name: string; last_name: string; email: string }) =>
      request<any>("/api/admin/reviewers", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    updateReviewer: (id: string, data: { first_name?: string; last_name?: string; active?: boolean }) =>
      request<any>(`/api/admin/reviewers/${id}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      }),
    createChallenge: (data: any) =>
      request<any>("/api/admin/challenges", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    createAssignment: (data: { challenge_id: string; candidate_emails: string[]; expires_in_days?: number }) =>
      request<any>("/api/admin/assignments", {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },

  config: {
    getPublic: () => request<any>("/api/config/public"),
  },
};
