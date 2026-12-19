"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Image from "next/image";

import { api } from "@/lib/api";
import { ROLE_BADGE, ROLE_LABEL } from "@/lib/roles";
import { useCurrentUser } from "@/lib/user-context";

const NAV = [
  { href: "/", label: "Overview", active: (p: string) => p === "/" },
  { href: "/chat", label: "Assistant", active: (p: string) => p.startsWith("/chat") },
  { href: "/documents", label: "Documents", active: (p: string) => p.startsWith("/documents") },
  { href: "/audit", label: "Audit log", active: (p: string) => p.startsWith("/audit") },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { user, users, setUserId } = useCurrentUser();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 15_000,
    retry: false,
  });

  const online = health.isSuccess;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white">
          <div className="flex items-center gap-3 px-6 pb-4 pt-6">
          <Image src="/logo.svg" alt="DocuPilot logo" width={36} height={36} priority />
          <div>
            <p className="text-lg font-semibold leading-tight tracking-tight">DocuPilot AI</p>
            <p className="text-xs text-slate-500">Document governance agent</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`block rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                item.active(pathname)
                  ? "bg-indigo-50 text-indigo-700"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="space-y-3 border-t border-slate-200 p-4">
          <div>
            <label htmlFor="acting-as" className="text-xs font-medium text-slate-500">
              Acting as
            </label>
            <select
              id="acting-as"
              value={user?.user_id ?? ""}
              onChange={(event) => setUserId(event.target.value)}
              disabled={users.length === 0}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-sm"
            >
              {users.map((u) => (
                <option key={u.user_id} value={u.user_id}>
                  {u.user_id} · {u.name}
                </option>
              ))}
            </select>
            {user && (
              <span
                className={`mt-2 inline-block rounded-full px-2 py-0.5 text-xs font-medium ${ROLE_BADGE[user.role]}`}
              >
                {ROLE_LABEL[user.role]}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span
              className={`h-2 w-2 rounded-full ${online ? "bg-emerald-500" : "bg-red-500"}`}
              aria-hidden
            />
            {health.isPending ? "Checking API..." : online ? `API online · ${health.data.model}` : "API offline"}
          </div>
        </div>
      </aside>

      <main className="min-w-0 flex-1">{children}</main>
    </div>
  );
}