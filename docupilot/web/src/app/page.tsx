"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { ROLE_BADGE, ROLE_LABEL } from "@/lib/roles";
import { useCurrentUser } from "@/lib/user-context";

function StatusTile({ label, value, ok }: { label: string; value: string; ok: boolean }) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <dt className="text-xs font-medium text-slate-500">{label}</dt>
      <dd className={`mt-1 text-sm font-semibold ${ok ? "text-slate-900" : "text-amber-600"}`}>
        {value}
      </dd>
    </div>
  );
}

export default function OverviewPage() {
  const queryClient = useQueryClient();
  const { users } = useCurrentUser();
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, retry: false });
  const buildIndex = useMutation({
    mutationFn: api.buildIndex,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["health"] }),
  });

  const status = health.data;

  return (
    <div className="mx-auto max-w-4xl space-y-8 px-8 py-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">DocuPilot AI</h1>
        <p className="mt-1 max-w-2xl text-slate-600">
          Search documents, validate metadata, detect duplicates and archive records under policy.
          Every archive action waits for human approval and is written to the audit log.
        </p>
        <Link
          href="/chat"
          className="mt-5 inline-block rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Start a conversation
        </Link>
      </header>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">System status</h2>

        {health.isError ? (
          <p className="mt-4 text-sm text-red-600">{(health.error as Error).message}</p>
        ) : !status ? (
          <p className="mt-4 text-sm text-slate-500">Checking the backend...</p>
        ) : (
          <>
            <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
              <StatusTile label="Model" value={status.model} ok />
              <StatusTile
                label="OpenAI key"
                value={status.openai_key_set ? "Configured" : "Missing (set it in .env)"}
                ok={status.openai_key_set}
              />
              <StatusTile
                label="Search index"
                value={status.index_built ? "Built" : "Not built yet"}
                ok={status.index_built}
              />
            </dl>

            {!status.index_built && (
              <div className="mt-4 flex items-center gap-3">
                <button
                  onClick={() => buildIndex.mutate()}
                  disabled={buildIndex.isPending}
                  className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50"
                >
                  {buildIndex.isPending ? "Building index..." : "Build search index"}
                </button>
                {buildIndex.isError && (
                  <span className="text-sm text-red-600">{(buildIndex.error as Error).message}</span>
                )}
              </div>
            )}
          </>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Demo users</h2>
        <ul className="mt-4 divide-y divide-slate-100">
          {users.map((u) => (
            <li key={u.user_id} className="flex items-center justify-between py-2 text-sm">
              <span>
                <span className="font-medium">{u.name}</span>
                <span className="ml-2 text-slate-500">
                  {u.user_id} · {u.department ?? "no department"}
                </span>
              </span>
              <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${ROLE_BADGE[u.role]}`}>
                {ROLE_LABEL[u.role]}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-slate-500">
          Switch users in the sidebar. Only admins and records managers can request, approve and
          execute archival.
        </p>
      </section>
    </div>
  );
}