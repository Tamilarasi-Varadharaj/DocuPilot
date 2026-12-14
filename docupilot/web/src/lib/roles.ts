import type { User } from "./types";

export const ROLE_LABEL: Record<User["role"], string> = {
  admin: "Admin",
  records_manager: "Records manager",
  employee: "Employee",
};

export const ROLE_BADGE: Record<User["role"], string> = {
  admin: "bg-violet-100 text-violet-700",
  records_manager: "bg-indigo-100 text-indigo-700",
  employee: "bg-slate-100 text-slate-600",
};