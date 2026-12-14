"use client";

import type { PendingApproval } from "@/lib/types";

interface Props {
  approval: PendingApproval;
  canDecide: boolean;
  deciderName: string;
  busy: boolean;
  onDecide: (approve: boolean) => void;
}

export function ApprovalCard({ approval, canDecide, deciderName, busy, onDecide }: Props) {
  const count = approval.documents.length;

  return (
    <section className="rounded-xl border border-amber-300 bg-amber-50 p-5">
      <p className="text-xs font-semibold uppercase tracking-wide text-amber-700">
        Approval required
      </p>
      <p className="mt-1 text-sm text-slate-800">
        Archive request <span className="font-mono font-semibold">{approval.request_id}</span> from{" "}
        {approval.requested_by} covers {count} document{count === 1 ? "" : "s"}. Nothing has been
        moved yet.
      </p>

      <div className="mt-3 overflow-x-auto rounded-lg border border-amber-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="bg-amber-100/60 text-xs text-slate-600">
            <tr>
              <th className="px-3 py-2 font-medium">ID</th>
              <th className="px-3 py-2 font-medium">Title</th>
              <th className="px-3 py-2 font-medium">Retain until</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {approval.documents.map((doc) => (
              <tr key={doc.doc_id}>
                <td className="px-3 py-2 font-mono text-xs">{doc.doc_id}</td>
                <td className="px-3 py-2">{doc.title}</td>
                <td className="px-3 py-2 text-slate-600">{doc.retain_until ?? "not set"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {approval.skipped.length > 0 && (
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer text-slate-700">
            {approval.skipped.length} document{approval.skipped.length === 1 ? "" : "s"} left out by
            policy
          </summary>
          <ul className="mt-2 space-y-1 text-slate-600">
            {approval.skipped.map((doc) => (
              <li key={doc.doc_id}>
                <span className="font-mono text-xs">{doc.doc_id}</span> {doc.title}{" "}
                <span className="text-xs text-slate-500">({doc.reasons.join(", ")})</span>
              </li>
            ))}
          </ul>
        </details>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button
          onClick={() => onDecide(true)}
          disabled={!canDecide || busy}
          className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Approve and archive
        </button>
        <button
          onClick={() => onDecide(false)}
          disabled={!canDecide || busy}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Reject
        </button>
        <span className="text-xs text-slate-600">
          {canDecide
            ? `Your decision is recorded as ${deciderName}.`
            : "Only an admin or records manager can decide. Switch user in the sidebar."}
        </span>
      </div>
    </section>
  );
}