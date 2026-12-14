"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { Badge, type Tone } from "@/components/Badge";
import { api } from "@/lib/api";
import { label } from "@/lib/format";
import type { DocumentRecord } from "@/lib/types";
import { useCurrentUser } from "@/lib/user-context";

const STATUS_TONE: Record<DocumentRecord["status"], Tone> = {
  approved: "green",
  draft: "slate",
  in_review: "amber",
  superseded: "violet",
};

const CONFIDENTIALITY_TONE: Record<DocumentRecord["confidentiality"], Tone> = {
  confidential: "red",
  internal: "slate",
  public: "green",
};

const SELECT = "rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm";

function isBlank(value: unknown): boolean {
  return value === null || value === undefined || value === "";
}

function hasMissingMetadata(doc: DocumentRecord): boolean {
  return [doc.project, doc.doc_type, doc.department, doc.owner, doc.retention_years].some(isBlank);
}

function Cell({ value }: { value: string | number | null }) {
  return isBlank(value) ? <span className="text-xs font-medium text-red-500">missing</span> : <>{value}</>;
}

export default function DocumentsPage() {
    const { user } = useCurrentUser();
    const { data, isPending, error, refetch, isFetching } = useQuery({
    queryKey: ["documents", user?.user_id],
    queryFn: () => api.documents(),
    enabled: !!user,
    refetchOnMount: "always",
  });

  const [search, setSearch] = useState("");
  const [project, setProject] = useState("");
  const [location, setLocation] = useState("");
  const [status, setStatus] = useState("");
  const [onlyMissing, setOnlyMissing] = useState(false);

  const documents = useMemo(() => data ?? [], [data]);
  const projects = useMemo(
    () => [...new Set(documents.map((d) => d.project).filter((p): p is string => !!p))].sort(),
    [documents],
  );
  const hashCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const doc of documents) counts.set(doc.file_hash, (counts.get(doc.file_hash) ?? 0) + 1);
    return counts;
  }, [documents]);

  const needle = search.trim().toLowerCase();
  const rows = documents.filter(
    (d) =>
      (!project || d.project === project) &&
      (!location || d.location === location) &&
      (!status || d.status === status) &&
      (!onlyMissing || hasMissingMetadata(d)) &&
      (!needle ||
        [d.doc_id, d.title, d.doc_type ?? "", d.owner ?? ""].some((text) =>
          text.toLowerCase().includes(needle),
        )),
  );

  return (
    <div className="space-y-6 px-8 py-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
          <p className="mt-1 text-sm text-slate-600">
            The repository index. Missing metadata is flagged in red, and identical files share a
            hash.
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {user?.role === "employee"
              ? `Showing public documents plus those in your department (${user.department ?? "none"}) or owned by you.`
              : "Showing all documents for your role."}
          </p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          {isFetching ? "Refreshing..." : "Refresh"}
        </button>
      </header>

      <div className="flex flex-wrap items-center gap-3">
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search ID, title, type, owner..."
          className="w-64 rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-indigo-500"
        />
        <select value={project} onChange={(e) => setProject(e.target.value)} className={SELECT}>
          <option value="">All projects</option>
          {projects.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <select value={location} onChange={(e) => setLocation(e.target.value)} className={SELECT}>
          <option value="">Active and archived</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className={SELECT}>
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="in_review">In review</option>
          <option value="approved">Approved</option>
          <option value="superseded">Superseded</option>
        </select>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={onlyMissing}
            onChange={(event) => setOnlyMissing(event.target.checked)}
          />
          Missing metadata only
        </label>
        <span className="ml-auto text-sm text-slate-500">
          {rows.length} of {documents.length} documents
        </span>
      </div>

      {error && <p className="text-sm text-red-600">{(error as Error).message}</p>}
      {isPending && <p className="text-sm text-slate-500">Loading documents...</p>}

      {data && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full min-w-[1100px] text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                {["ID", "Title", "Type", "Project", "Department", "Owner", "Status", "Ver.", "Access", "Created", "Retention", "Location", "Hash"].map(
                  (heading) => (
                    <th key={heading} className="px-3 py-2.5 font-medium">
                      {heading}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((doc) => {
                const duplicated = (hashCounts.get(doc.file_hash) ?? 0) > 1;
                return (
                  <tr key={doc.doc_id} className="hover:bg-slate-50">
                    <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">
                      {doc.doc_id}
                      {doc.legal_hold && (
                        <span className="ml-2">
                          <Badge tone="red">legal hold</Badge>
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2 font-medium">{doc.title}</td>
                    <td className="px-3 py-2"><Cell value={doc.doc_type} /></td>
                    <td className="px-3 py-2"><Cell value={doc.project} /></td>
                    <td className="px-3 py-2"><Cell value={doc.department} /></td>
                    <td className="px-3 py-2"><Cell value={doc.owner} /></td>
                    <td className="px-3 py-2">
                      <Badge tone={STATUS_TONE[doc.status]}>{label(doc.status)}</Badge>
                    </td>
                    <td className="px-3 py-2">v{doc.version}</td>
                    <td className="px-3 py-2">
                      <Badge tone={CONFIDENTIALITY_TONE[doc.confidentiality]}>{doc.confidentiality}</Badge>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2 text-slate-600">{doc.created_date}</td>
                    <td className="px-3 py-2">
                      {isBlank(doc.retention_years) ? (
                        <span className="text-xs font-medium text-red-500">missing</span>
                      ) : (
                        `${doc.retention_years} yrs`
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <Badge tone={doc.location === "archived" ? "slate" : "indigo"}>{doc.location}</Badge>
                      {doc.archived_at && (
                        <div className="mt-0.5 text-xs text-slate-500">{doc.archived_at}</div>
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <code
                        className={`rounded px-1.5 py-0.5 text-xs ${
                          duplicated ? "bg-amber-100 text-amber-800" : "text-slate-500"
                        }`}
                        title={duplicated ? "Another document has an identical file hash" : undefined}
                      >
                        {doc.file_hash}
                      </code>
                    </td>
                  </tr>
                );
              })}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={13} className="px-3 py-8 text-center text-slate-500">
                    No documents match these filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}