"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQuery } from "@tanstack/react-query";

import { api, setApiUser } from "@/lib/api";
import type { User } from "@/lib/types";

const STORAGE_KEY = "docupilot.userId";
const DEFAULT_USER_ID = "U002";

interface UserContextValue {
  user: User | null;
  users: User[];
  setUserId: (id: string) => void;
  isLoading: boolean;
  error: Error | null;
}

const UserContext = createContext<UserContextValue | null>(null);

export function UserProvider({ children }: { children: ReactNode }) {
  const { data, isLoading, error } = useQuery({ queryKey: ["users"], queryFn: api.users });
  const users = useMemo(() => data ?? [], [data]);
  const [storedId, setStoredId] = useState<string | null>(null);
  const [storageRead, setStorageRead] = useState(false);

  useEffect(() => {
    try {
      setStoredId(window.localStorage.getItem(STORAGE_KEY));
    } catch {
      // storage unavailable: the default user is used
    }
    setStorageRead(true);
  }, []);

  const setUserId = useCallback((id: string) => {
    setStoredId(id);
    try {
      window.localStorage.setItem(STORAGE_KEY, id);
    } catch {
      // ignore: the choice just won't survive a refresh
    }
  }, []);

  const user = useMemo(
    () =>
      !storageRead
        ? null
        : (users.find((u) => u.user_id === storedId) ??
          users.find((u) => u.user_id === DEFAULT_USER_ID) ??
          users[0] ??
          null),
    [users, storedId, storageRead],
  );

    // Set during render (not in an effect) so child queries already carry the user header.
  setApiUser(user?.user_id ?? null);
  const value = useMemo(
    () => ({ user, users, setUserId, isLoading, error: (error as Error | null) ?? null }),
    [user, users, setUserId, isLoading, error],
  );

  return <UserContext.Provider value={value}>{children}</UserContext.Provider>;
}

export function useCurrentUser(): UserContextValue {
  const context = useContext(UserContext);
  if (!context) throw new Error("useCurrentUser must be used inside UserProvider");
  return context;
}