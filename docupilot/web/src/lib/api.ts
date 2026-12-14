import type {
  ArchiveRequest,
  AuditEntry,
  DocumentFilters,
  DocumentRecord,
  Health,
  TurnResponse,
  User,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let currentUserId: string | null = null;

export function setApiUser(id: string | null) {
  currentUserId = id;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      ...init,
           headers: {
        "Content-Type": "application/json",
        ...(currentUserId ? { "X-User-Id": currentUserId } : {}),
        ...init?.headers,
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError("Cannot reach the DocuPilot API. Is the backend running on port 8000?", 0);
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
      else if (body.detail) message = "The request was not valid.";
    } catch {
      // keep the default message
    }
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as T;
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  health: () => request<Health>("/api/health"),
  users: () => request<User[]>("/api/users"),

  chat: (threadId: string, userId: string, message: string) =>
    request<TurnResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ thread_id: threadId, user_id: userId, message }),
    }),

  approve: (threadId: string, approve: boolean, decidedBy: string) =>
    request<TurnResponse>("/api/approval", {
      method: "POST",
      body: JSON.stringify({ thread_id: threadId, approve, decided_by: decidedBy }),
    }),

  thread: (threadId: string) => request<TurnResponse>(`/api/threads/${threadId}`),

  documents: (filters: DocumentFilters = {}) =>
    request<DocumentRecord[]>(`/api/documents${query({ ...filters })}`),

  audit: (docId?: string, limit = 100) =>
    request<AuditEntry[]>(`/api/audit${query({ doc_id: docId, limit })}`),

  archiveRequests: (status?: string) =>
    request<ArchiveRequest[]>(`/api/archive-requests${query({ status })}`),

  buildIndex: () => request<{ chunks: number }>("/api/index", { method: "POST" }),
};