const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";
export type RoutineTask = {code: string; title: string; target: number; progress: number; updated_by: string | null};
export type RoutineData = {date: string; scope: "office"; tasks: RoutineTask[]};
export function moscowToday() {
  const parts = new Intl.DateTimeFormat("en-CA", {timeZone: "Europe/Moscow", year: "numeric", month: "2-digit", day: "2-digit"}).formatToParts(new Date());
  const value = (type: string) => parts.find(p => p.type === type)?.value;
  return `${value("year")}-${value("month")}-${value("day")}`;
}
export async function fetchRoutine(date: string): Promise<RoutineData> {
  const res = await fetch(`${base}/api/crm/daily-routine/?date=${encodeURIComponent(date)}`, {credentials: "include", cache: "no-store"});
  if (!res.ok) throw new Error("Не удалось загрузить задачи");
  return res.json();
}
export async function saveRoutine(date: string, code: string, progress: number): Promise<RoutineData> {
  const cookie = () => document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)?.[1];
  if (!cookie()) await fetch(`${base}/api/auth/csrf/`, {credentials: "include"});
  const res = await fetch(`${base}/api/crm/daily-routine/`, {method: "PATCH", credentials: "include", headers: {"Content-Type": "application/json", "X-CSRFToken": decodeURIComponent(cookie() ?? "")}, body: JSON.stringify({date, code, progress})});
  if (!res.ok) throw new Error("Не удалось сохранить. Попробуйте еще раз.");
  return res.json();
}
