"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { Badge, type Tone } from "@/components/Badge";
import { api } from "@/lib/api";
import { formatTime, label } from "@/lib/format";
import type { ArchiveRequest, AuditEntry } from "@/lib/types";
import { useCurrentUser } from "@/lib/user-context";

const OUTCOME_TONE: Record<AuditEntry["outcome"], Tone> = {
  success: "green",
  denied: "red",
  blocked: "amber",
  failed: "orange",
};

const REQUEST_TONE: Record<ArchiveRequest["status"], Tone> = {
  pending_approval: "amber",
  approved: "indigo",
  rejected: "slate",
  executed: "green",
  failed: "red",
};

const OUTCOMES: AuditEntry["outcome"][] = ["success", "denied", "blocked", "failed"];

export default function AuditPage() {
    const { user } = useCurrentUser();
  const [docId, setDocId] = useState("");
  const [outcome, setOutcome] = useState<AuditEntry["outcome"] | "">("");
  const doc = docId.trim().toUpperCase();

  const audit = useQuery({
    queryKey: ["audit", user?.user_id, doc],
    queryFn: () => api.audit(doc || undefined, 200),
    enabled: !!user,
    refetchInterval: 10_000,
    refetchOnMount: "always",
  });
  const requests = useQuery({
    queryKey: ["archive-requests", user?.user_id],
    queryFn: () => api.archiveRequests(),
    enabled: !!user,
    refetchInterval: 10_000,
    refetchOnMount: "always",
  });

  const entries = (audit.data ?? []).filter((e) => !outcome || e.outcome === outcome);

  return (
    <div className="space-y-10 px-8 py-8">
      <section className="space-y-4">
        <header>
          <h1 className="text-2xl font-semibold tracking-tight">Audit log</h1>
          <p className="mt-1 text-sm text-slate-600">
            Every action, including refused ones. Entries are append-only and refresh every 10
            seconds.
          </p>
         <p className="text-xs text-slate-500">
          {user?.role === "employee"
            ? "Showing only your own actions."
            : "Showing all actions for your role."}
        </p>
        </header>

        <div className="flex flex-wrap items-center gap-3">
          <input
            value={docId}
            onChange={(event) => setDocId(event.target.value)}
            placeholder="Filter by document ID, e.g. D001"
            className="w-64 rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-indigo-500"
          />
          <div className="flex gap-1.5">
            {OUTCOMES.map((value) => (
              <button
                key={value}
                onClick={() => setOutcome(outcome === value ? "" : value)}
                className={`rounded-full border px-3 py-1 text-xs font-medium ${
                  outcome === value
                    ? "border-indigo-600 bg-indigo-600 text-white"
                    : "border-slate-300 text-slate-600 hover:bg-slate-50"
                }`}
              >
                {value}
              </button>
            ))}
          </div>
          <span className="ml-auto text-sm text-slate-500">{entries.length} entries</span>
        </div>

        {audit.error && <p className="text-sm text-red-600">{(audit.error as Error).message}</p>}
        {audit.isPending && <p className="text-sm text-slate-500">Loading audit log...</p>}

        {audit.data && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full min-w-[800px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  {["#", "Time", "Actor", "Action", "Document", "Outcome", "Details"].map((h) => (
                    <th key={h} className="px-3 py-2.5 font-medium">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {entries.map((entry) => (
                  <tr key={entry.id} className="align-top hover:bg-slate-50">
                    <td className="px-3 py-2 text-xs text-slate-400">{entry.id}</td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-600">
                      {formatTime(entry.timestamp)}
                    </td>
                    <td className="px-3 py-2 font-mono text-xs">{entry.actor}</td>
                    <td className="px-3 py-2">{label(entry.action)}</td>
                    <td className="px-3 py-2 font-mono text-xs">{entry.doc_id ?? "—"}</td>
                    <td className="px-3 py-2">
                      <Badge tone={OUTCOME_TONE[entry.outcome]}>{entry.outcome}</Badge>
                    </td>
                    <td className="px-3 py-2">
                      {entry.details ? (
                        <details>
                          <summary className="cursor-pointer text-xs text-indigo-600">view</summary>
                          <pre className="mt-1 max-w-md overflow-x-auto rounded bg-slate-50 p-2 text-xs text-slate-600">
                            {JSON.stringify(entry.details, null, 2)}
                          </pre>
                        </details>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
                {entries.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-3 py-8 text-center text-slate-500">
                      No audit entries match.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="text-lg font-semibold tracking-tight">Archive requests</h2>
        {requests.error && <p className="text-sm text-red-600">{(requests.error as Error).message}</p>}
        {requests.data && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full min-w-[800px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  {["Request", "Status", "Requested by", "Documents", "Decided by", "Created", "Executed"].map(
                    (h) => (
                      <th key={h} className="px-3 py-2.5 font-medium">
                        {h}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {requests.data.map((r) => (
                  <tr key={r.request_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-mono text-xs">{r.request_id}</td>
                    <td className="px-3 py-2">
                      <Badge tone={REQUEST_TONE[r.status]}>{label(r.status)}</Badge>
                    </td>
                    <td className="px-3 py-2 font-mono text-xs">{r.requested_by}</td>
                    <td className="px-3 py-2 font-mono text-xs">{r.doc_ids.join(", ")}</td>
                    <td className="px-3 py-2 font-mono text-xs">{r.decided_by ?? "—"}</td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-600">{formatTime(r.created_at)}</td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-600">{formatTime(r.executed_at)}</td>
                  </tr>
                ))}
                {requests.data.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-3 py-8 text-center text-slate-500">
                      No archive requests yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}