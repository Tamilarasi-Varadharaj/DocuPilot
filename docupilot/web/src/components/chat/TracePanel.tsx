"use client";

import type { TraceStep } from "@/lib/types";

const HIDDEN = new Set(["node", "duration_ms", "prompt_tokens", "completion_tokens"]);

export function TracePanel({ trace }: { trace: TraceStep[] }) {
  if (trace.length === 0) return null;

  const totalMs = trace.reduce((sum, step) => sum + (step.duration_ms ?? 0), 0);
  const totalTokens = trace.reduce(
    (sum, step) => sum + (step.prompt_tokens ?? 0) + (step.completion_tokens ?? 0),
    0,
  );

  return (
    <details className="rounded-lg border border-slate-200 bg-white text-sm">
      <summary className="cursor-pointer select-none px-4 py-2 font-medium text-slate-700">
        Action trace · {trace.length} steps · {(totalMs / 1000).toFixed(1)} s
        {totalTokens > 0 && ` · ${totalTokens.toLocaleString()} tokens`}
      </summary>
      <ol className="space-y-3 border-t border-slate-100 px-4 py-3">
        {trace.map((step, index) => {
          const detail = Object.fromEntries(
            Object.entries(step).filter(
              ([key, value]) =>
                !HIDDEN.has(key) &&
                value !== null &&
                value !== "" &&
                !(Array.isArray(value) && value.length === 0),
            ),
          );
          const tokens = (step.prompt_tokens ?? 0) + (step.completion_tokens ?? 0);

          return (
            <li key={index}>
              <div className="flex items-center gap-2">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-100 text-xs font-semibold text-indigo-700">
                  {index + 1}
                </span>
                <code className="text-xs font-semibold">{step.node}</code>
                <span className="text-xs text-slate-500">
                  {step.duration_ms ?? 0} ms{tokens > 0 && ` · ${tokens} tokens`}
                </span>
              </div>
              {Object.keys(detail).length > 0 && (
                <pre className="mt-1 overflow-x-auto rounded bg-slate-50 p-2 text-xs text-slate-600">
                  {JSON.stringify(detail, null, 2)}
                </pre>
              )}
            </li>
          );
        })}
      </ol>
    </details>
  );
}