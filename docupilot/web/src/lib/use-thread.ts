"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "./api";
import type { TraceStep, TurnResponse } from "./types";

/** One conversation: history, pending approval, and the actions that change them. */
export function useThread(threadId: string) {
  const queryClient = useQueryClient();
  const queryKey = ["thread", threadId] as const;
  const [trace, setTrace] = useState<TraceStep[]>([]);

  const thread = useQuery({ queryKey, queryFn: () => api.thread(threadId) });

  const applyTurn = (turn: TurnResponse) => {
    queryClient.setQueryData(queryKey, turn);
    setTrace(turn.trace);
  };
  const resync = () => queryClient.invalidateQueries({ queryKey });

  const send = useMutation({
    mutationFn: ({ userId, text }: { userId: string; text: string }) =>
      api.chat(threadId, userId, text),
    onMutate: ({ text }) => {
      // show the user's message immediately
      queryClient.setQueryData<TurnResponse>(queryKey, (current) =>
        current
          ? { ...current, messages: [...current.messages, { role: "user", content: text }] }
          : current,
      );
    },
    onSuccess: applyTurn,
    onError: resync,
  });

  const approve = useMutation({
    mutationFn: ({ approve: decision, decidedBy }: { approve: boolean; decidedBy: string }) =>
      api.approve(threadId, decision, decidedBy),
    onSuccess: applyTurn,
    onError: resync,
  });

  return { thread, send, approve, trace };
}