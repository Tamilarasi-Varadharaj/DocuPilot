/** SQLite stores UTC as "YYYY-MM-DD HH:MM:SS"; show it in the viewer's local time. */
export function formatTime(value: string | null): string {
  if (!value) return "—";
  const date = new Date(`${value.replace(" ", "T")}Z`);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "medium" });
}

export function label(value: string): string {
  return value.replaceAll("_", " ");
}