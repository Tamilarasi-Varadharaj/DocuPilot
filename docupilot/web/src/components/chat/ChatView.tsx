"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";

import { ApprovalCard } from "@/components/chat/ApprovalCard";
import { TracePanel } from "@/components/chat/TracePanel";
import { useThread } from "@/lib/use-thread";
import { useCurrentUser } from "@/lib/user-context";

const EXAMPLES = [
  "Find the latest approved vendor agreement for Project Apollo",
  "Find all contracts that are missing mandatory metadata",
  "Are there any duplicate documents in Project Helios?",
  "Identify documents eligible for archival from Project Apollo",
  "Archive documents D005 and D006",
  "Retrieve the archived contract for Project Apollo",
];

const MARKDOWN_STYLES =
  "[&_p]:mb-2 [&_p:last-child]:mb-0 [&_ul]:mb-2 [&_ul]:list-disc [&_ul]:pl-5 " +
  "[&_ol]:mb-2 [&_ol]:list-decimal [&_ol]:pl-5 [&_li]:mb-0.5 [&_strong]:font-semibold " +
  "[&_code]:rounded [&_code]:bg-slate-100 [&_code]:px-1 [&_code]:text-[0.85em]";

interface Props {
  threadId: string;
  onNewConversation: () => void;
}

export function ChatView({ threadId, onNewConversation }: Props) {
  const { user } = useCurrentUser();
  const { thread, send, approve, trace } = useThread(threadId);
  const [draft, setDraft] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  const messages = thread.data?.messages ?? [];
  const pending = thread.data?.pending_approval ?? null;
  const busy = send.isPending || approve.isPending;
  const canDecide = user?.role === "admin" || user?.role === "records_manager";
  const error = (send.error ?? approve.error ?? thread.error) as Error | null;
  const ready = thread.isSuccess && user !== null;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, pending, busy]);

  function submit(text: string) {
    const value = text.trim();
    if (!value || !user || !ready || busy || pending) return;
    setDraft("");
    send.mutate({ userId: user.user_id, text: value });
  }

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-8 py-4">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Assistant</h1>
          <p className="text-xs text-slate-500">
            Conversation <code>{threadId}</code> · saved on the server, so a refresh or restart keeps it
          </p>
        </div>
        <button
          onClick={onNewConversation}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          New conversation
        </button>
      </header>

      <div className="flex-1 overflow-y-auto px-8 py-6">
        <div className="mx-auto max-w-3xl space-y-4">
          {thread.isPending && <p className="text-sm text-slate-500">Loading conversation...</p>}

          {thread.isSuccess && messages.length === 0 && !pending && (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6">
              <p className="font-medium">Ask about your documents</p>
              <p className="mt-1 text-sm text-slate-600">
                Archiving always waits for human approval. Try one of these:
              </p>
              <div className="mt-4 grid gap-2 sm:grid-cols-2">
                {EXAMPLES.map((example) => (
                  <button
                    key={example}
                    onClick={() => submit(example)}
                    disabled={!ready || busy}
                    className="rounded-lg border border-slate-200 px-3 py-2 text-left text-sm text-slate-700 hover:border-indigo-300 hover:bg-indigo-50 disabled:opacity-50"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((message, index) =>
            message.role === "user" ? (
              <div key={index} className="flex justify-end">
                <div className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-indigo-600 px-4 py-2.5 text-sm text-white">
                  {message.content}
                </div>
              </div>
            ) : (
              <div key={index} className="flex justify-start">
                <div
                  className={`max-w-[85%] rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-3 text-sm shadow-sm ${MARKDOWN_STYLES}`}
                >
                  <ReactMarkdown>{message.content}</ReactMarkdown>
                </div>
              </div>
            ),
          )}

          {busy && (
            <div className="flex justify-start">
              <div className="rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
                {approve.isPending ? "Processing your decision..." : "Working on it..."}
              </div>
            </div>
          )}

          {pending && user && (
            <ApprovalCard
              approval={pending}
              canDecide={canDecide}
              deciderName={user.name}
              busy={busy}
              onDecide={(decision) =>
                approve.mutate({ approve: decision, decidedBy: user.user_id })
              }
            />
          )}

          <TracePanel trace={trace} />
          <div ref={bottomRef} />
        </div>
      </div>

      <footer className="border-t border-slate-200 bg-white px-8 py-4">
        <div className="mx-auto max-w-3xl">
          {error && (
            <p className="mb-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
              {error.message}
            </p>
          )}
          <div className="flex items-end gap-3">
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  submit(draft);
                }
              }}
              rows={1}
              maxLength={2000}
              disabled={!ready || busy || pending !== null}
              placeholder={
                pending
                  ? "Waiting for the approval decision above..."
                  : "Ask about documents, metadata, duplicates, archival..."
              }
              className="max-h-40 min-h-[44px] flex-1 resize-none rounded-xl border border-slate-300 px-4 py-2.5 text-sm outline-none focus:border-indigo-500 disabled:bg-slate-50"
            />
            <button
              onClick={() => submit(draft)}
              disabled={!ready || busy || pending !== null || draft.trim() === ""}
              className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Send
            </button>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Acting as {user ? `${user.name} (${user.role.replace("_", " ")})` : "..."} · Enter to send,
            Shift+Enter for a new line
          </p>
        </div>
      </footer>
    </div>
  );
}