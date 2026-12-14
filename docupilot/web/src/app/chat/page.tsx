"use client";

import { Suspense, useEffect, useRef } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { ChatView } from "@/components/chat/ChatView";
import { useCurrentUser } from "@/lib/user-context";

const THREAD_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;

function newThreadId(): string {
  return `chat-${crypto.randomUUID().slice(0, 8)}`;
}

function ChatRoute() {
  const router = useRouter();
  const params = useSearchParams();
  const { user } = useCurrentUser();
  const raw = params.get("thread");
  const threadId = raw && THREAD_PATTERN.test(raw) ? raw : null;
  const previousUserId = useRef<string | null>(null);

  useEffect(() => {
    if (!threadId) router.replace(`/chat?thread=${newThreadId()}`);
  }, [threadId, router]);

  // A conversation belongs to one user: switching user starts a new one.
  useEffect(() => {
    const id = user?.user_id ?? null;
    if (id && previousUserId.current && previousUserId.current !== id) {
      router.push(`/chat?thread=${newThreadId()}`);
    }
    if (id) previousUserId.current = id;
  }, [user?.user_id, router]);

  if (!threadId) return null;

  return (
    <ChatView
      key={threadId}
      threadId={threadId}
      onNewConversation={() => router.push(`/chat?thread=${newThreadId()}`)}
    />
  );
}

export default function ChatPage() {
  return (
    <Suspense fallback={null}>
      <ChatRoute />
    </Suspense>
  );
}