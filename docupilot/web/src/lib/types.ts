export interface User {
  user_id: string;
  name: string;
  role: "admin" | "records_manager" | "employee";
  department: string | null;
}

export interface Health {
  status: string;
  model: string;
  openai_key_set: boolean;
  index_built: boolean;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface TraceStep {
  node: string;
  duration_ms?: number;
  prompt_tokens?: number;
  completion_tokens?: number;
  [key: string]: unknown;
}

export interface PendingApproval {
  type: "archive_approval";
  request_id: string;
  requested_by: string;
  documents: { doc_id: string; title: string; retain_until: string | null }[];
  skipped: { doc_id: string; title: string; reasons: string[] }[];
}

export interface TurnResponse {
  thread_id: string;
  reply: string | null;
  pending_approval: PendingApproval | null;
  trace: TraceStep[];
  messages: ChatMessage[];
}

export interface DocumentRecord {
  doc_id: string;
  title: string;
  doc_type: string | null;
  project: string | null;
  department: string | null;
  owner: string | null;
  status: "draft" | "in_review" | "approved" | "superseded";
  version: number;
  confidentiality: "public" | "internal" | "confidential";
  file_name: string;
  file_hash: string;
  created_date: string;
  retention_years: number | null;
  legal_hold: boolean;
  location: "active" | "archived";
  archived_at: string | null;
}

export interface AuditEntry {
  id: number;
  timestamp: string;
  actor: string;
  action: string;
  doc_id: string | null;
  outcome: "success" | "denied" | "blocked" | "failed";
  details: Record<string, unknown> | null;
}

export interface ArchiveRequest {
  request_id: string;
  thread_id: string | null;
  requested_by: string;
  doc_ids: string[];
  status: "pending_approval" | "approved" | "rejected" | "executed" | "failed";
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
  executed_at: string | null;
}

export interface DocumentFilters {
  project?: string;
  location?: "active" | "archived";
  status?: DocumentRecord["status"];
}