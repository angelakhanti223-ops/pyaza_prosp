"use client";

import { useEffect, useState } from "react";
import {
  fetchDashboard,
  fetchPlan,
  fetchWorkSummary,
  type DashboardData,
  type DashboardPeriod,
  type PlanData,
  type WorkSummaryData,
} from "@/lib/dashboardApi";
import { listManagers, type CrmUser } from "@/lib/crmApi";
import { useCrmAuth } from "@/components/crm/CrmAuthProvider";
import {moscowToday} from "@/lib/dailyRoutineApi";
import OfficeGoalsPanel from "@/components/crm/OfficeGoalsPanel";
import DailyOfficeRoutine from "@/components/dashboard/DailyOfficeRoutine";
import OfficeWorkCalendar from "@/components/dashboard/OfficeWorkCalendar";
import JourneyBanner from "@/components/dashboard/JourneyBanner";
import SimpleBarChart from "@/components/dashboard/SimpleBarChart";
import SimplePieChart from "@/components/dashboard/SimplePieChart";

const PERIODS: { value: DashboardPeriod; label: string }[] = [
  { value: "current_month", label: "Текущий месяц" },
  { value: "last_month", label: "Прошлый месяц" },
];

function formatMoney(value: number): string {
  return new Intl.NumberFormat("ru-RU").format(value) + " ₽";
}

const MONTH_LABELS = [
  "", "январь", "февраль", "март", "апрель", "май", "июнь",
  "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь",
];

export default function CrmDashboardPage() {
  const { user } = useCrmAuth();
  const isHead = user?.is_head ?? false;

  const [period, setPeriod] = useState<DashboardPeriod>("current_month");
  const [managerId, setManagerId] = useState<string>("");
  const [managers, setManagers] = useState<CrmUser[]>([]);
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [plan, setPlan] = useState<PlanData | null>(null);
  const [planError, setPlanError] = useState("");
  const [planRetry, setPlanRetry] = useState(0);
  const [summary, setSummary] = useState<WorkSummaryData | null>(null);

  useEffect(() => {
    if (isHead) listManagers().then(setManagers);
  }, [isHead]);

  useEffect(() => {
    fetchWorkSummary().then(setSummary);
  }, []);

  useEffect(() => {
    let active = true;
    const [year, month] = moscowToday().slice(0, 7).split("-").map(Number);
    const selected = new Date(year, month - (period === "last_month" ? 2 : 1), 1);
    fetchPlan({year: selected.getFullYear(), month: selected.getMonth()+1})
      .then(result => {if(active){setPlan(result);setPlanError("");}})
      .catch(() => {if(active)setPlanError("Не удалось загрузить персональные планы и зарплату.");});
    return () => {active = false;};
  }, [period, planRetry]);

  useEffect(() => {
    let active = true;
    const timeout = setTimeout(() => {
      setLoading(true);
      fetchDashboard({ period, manager: managerId ? Number(managerId) : undefined }).then((res) => {
        if (active) {
          setData(res);
          setLoading(false);
        }
      });
    }, 0);
    return () => {
      active = false;
      clearTimeout(timeout);
    };
  }, [period, managerId]);

  return (
    <div>
      <JourneyBanner>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold text-navy">
              Дашборд {data?.scope === "department" ? "отдела" : "менеджера"}
            </h1>
            {data && (
              <p className="mt-0.5 text-xs text-foreground/50">
                {MONTH_LABELS[data.period.month]} {data.period.year}
              </p>
            )}
          </div>

          <div className="flex gap-2">
            {isHead && (
              <select
                value={managerId}
                onChange={(e) => setManagerId(e.target.value)}
                className="rounded-xl border border-black/10 bg-white px-3 py-2 text-sm outline-none focus:border-blue"
              >
                <option value="">Весь отдел</option>
                {managers.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name}
                  </option>
                ))}
              </select>
            )}
            <div className="flex overflow-hidden rounded-xl border border-black/10 bg-white text-sm">
              {PERIODS.map((p) => (
                <button
                  key={p.value}
                  onClick={() => {if(period !== p.value){setPlan(null);setPlanError("");setPeriod(p.value);}}}
                  className={`px-3.5 py-2 ${period === p.value ? "bg-navy text-white" : "text-navy/70 hover:bg-blue-light"}`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </JourneyBanner>

      {planError && <div role="alert" className="mb-6 rounded-2xl bg-white p-5 text-sm text-red-600">{planError} <button className="underline" onClick={()=>setPlanRetry(n=>n+1)}>Повторить</button></div>}
      {!plan && !planError && <div role="status" className="mb-6 rounded-2xl bg-white p-5 text-sm text-foreground/60">Загружаем персональные планы и зарплату…</div>}
      {plan && (
        <div className="mb-6 rounded-2xl border border-black/5 bg-white p-5">
          <h2 className="mb-4 text-sm font-semibold text-navy">
            План на {MONTH_LABELS[plan.month]} {plan.year}
          </h2>
          {plan.rows.length === 0 && <p className="mb-4 text-sm text-foreground/60">Персональные планы на этот месяц еще не заданы. Общие цели офиса показаны отдельно ниже.</p>}
          <div className="flex flex-col gap-3">
            {plan.rows.map((row) => (
              <div key={row.manager_id}>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-foreground/60">
                  <span>{row.manager_name}</span>
                  <span>
                    {formatMoney(row.actual)} / {formatMoney(row.target)} · {row.percent}%
                  </span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-blue-light">
                  <div
                    className={`h-full rounded-full ${row.percent >= 100 ? "bg-green-500" : row.percent >= 70 ? "bg-gold" : "bg-blue"}`}
                    style={{ width: `${Math.min(row.percent, 100)}%` }}
                  />
                </div>
                <div className="mt-1 text-xs text-foreground/50">
                  {row.tier_name ? (
                    <>
                      Уровень: <span className="font-medium text-navy">{row.tier_name}</span>
                      {" "}({row.commission_percent}% от своей комиссии)
                      {row.next_tier_name && (
                        <> · до «{row.next_tier_name}» осталось {formatMoney(Math.max(row.target - row.actual, 0))}</>
                      )}
                    </>
                  ) : (
                    <>До Минимума осталось {formatMoney(Math.max(row.target - row.actual, 0))}</>
                  )}
                </div>
                <div className="mt-1 text-right text-xs font-semibold text-gold">
                  Зарплата на сейчас: {formatMoney(row.salary)}
                </div>
              </div>
            ))}
          </div>
          {plan.rows.length > 1 && (
            <div className="mt-4 flex items-center justify-between border-t border-black/5 pt-3 text-sm font-semibold text-navy">
              <span>Итого офис</span>
              <span>
                {formatMoney(plan.actual_total)} / {formatMoney(plan.target_total)}
              </span>
            </div>
          )}
        </div>
      )}

      {summary && (
        <div className="mb-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="rounded-2xl border border-black/5 bg-white p-5">
            <h2 className="mb-4 text-sm font-semibold text-navy">Задачи</h2>
            <div className="flex gap-4">
              <div>
                <p className="text-xs text-foreground/50">Сегодня</p>
                <p className="mt-1 text-2xl font-bold text-navy">{summary.tasks.today}</p>
              </div>
              <div>
                <p className="text-xs text-foreground/50">Просрочено</p>
                <p className={`mt-1 text-2xl font-bold ${summary.tasks.overdue > 0 ? "text-red-600" : "text-navy"}`}>
                  {summary.tasks.overdue}
                </p>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-black/5 bg-white p-5">
            <h2 className="mb-4 text-sm font-semibold text-navy">Обращения в работе — {summary.leads_total}</h2>
            {summary.leads_by_status.filter((row) => row.count > 0).length === 0 ? (
              <p className="text-sm text-foreground/40">Нет обращений в работе</p>
            ) : (
              <div className="flex flex-col gap-2">
                {summary.leads_by_status
                  .filter((row) => row.count > 0)
                  .map((row) => (
                    <div key={row.status} className="flex items-center justify-between text-sm">
                      <span className="text-foreground/70">{row.status_display}</span>
                      <span className="font-semibold text-navy">{row.count}</span>
                    </div>
                  ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-black/5 bg-white p-5">
            <h2 className="mb-4 text-sm font-semibold text-navy">Заявки в работе — {summary.requests_total}</h2>
            {summary.requests_by_status.length === 0 ? (
              <p className="text-sm text-foreground/40">Нет заявок в работе</p>
            ) : (
              <div className="flex flex-col gap-2">
                {summary.requests_by_status.map((row) => (
                  <div key={row.status_name} className="flex items-center justify-between text-sm">
                    <span className="text-foreground/70">{row.status_name}</span>
                    <span className="font-semibold text-navy">{row.count}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <div className="mb-6 grid gap-6">{isHead && <OfficeGoalsPanel />}<OfficeWorkCalendar /><DailyOfficeRoutine /></div>

      {loading || !data ? (
        <p className="text-sm text-foreground/50">Загрузка…</p>
      ) : (
        <div className="flex flex-col gap-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-2xl border border-black/5 bg-white p-5">
              <p className="text-xs text-foreground/50">Новых заявок за месяц</p>
              <p className="mt-1 text-2xl font-bold text-navy">{data.new_leads_count}</p>
            </div>
            <div className="rounded-2xl border border-black/5 bg-white p-5">
              <p className="text-xs text-foreground/50">Сумма сделок, закрытых в этом месяце</p>
              <p className="mt-1 text-2xl font-bold text-navy">{formatMoney(data.deal_amount_total)}</p>
            </div>
            <div className="rounded-2xl border border-black/5 bg-white p-5">
              <p className="text-xs text-foreground/50">Комиссия за месяц</p>
              <p className="mt-1 text-2xl font-bold text-gold">{formatMoney(data.commission_total)}</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-black/5 bg-white p-5">
              <h2 className="mb-4 text-sm font-semibold text-navy">Заявки по статусам воронки</h2>
              <div className="flex flex-col gap-2">
                {data.leads_by_status.map((row) => (
                  <div key={row.status} className="flex items-center justify-between text-sm">
                    <span className="text-foreground/70">{row.status_display}</span>
                    <span className="font-semibold text-navy">{row.count}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-black/5 bg-white p-5">
              <h2 className="mb-4 text-sm font-semibold text-navy">Конверсия по этапам воронки</h2>
              <div className="flex flex-col gap-3">
                {data.conversion.map((row) => (
                  <div key={row.status}>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-foreground/60">
                      <span>{row.status_display}</span>
                      <span>
                        {row.count} · {row.percent}%
                      </span>
                    </div>
                    <div className="mt-1 h-2 overflow-hidden rounded-full bg-blue-light">
                      <div className="h-full rounded-full bg-blue" style={{ width: `${row.percent}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-black/5 bg-white p-5">
            <h2 className="mb-4 text-sm font-semibold text-navy">Динамика заявок по дням</h2>
            <SimpleBarChart
              data={data.daily_dynamics.map((d) => ({
                label: new Date(d.date).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit" }),
                value: d.count,
              }))}
            />
          </div>

          <div className="rounded-2xl border border-black/5 bg-white p-5">
            <h2 className="mb-4 text-sm font-semibold text-navy">Продажи туров</h2>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div>
                <p className="text-xs text-foreground/50">Продано туров</p>
                <p className="mt-1 text-2xl font-bold text-navy">{data.deals_count}</p>
              </div>
              <div>
                <p className="text-xs text-foreground/50">Стоимость проданных туров</p>
                <p className="mt-1 text-2xl font-bold text-navy">{formatMoney(data.deal_amount_total)}</p>
              </div>
              <div>
                <p className="text-xs text-foreground/50">Средняя стоимость тура</p>
                <p className="mt-1 text-2xl font-bold text-navy">{formatMoney(data.avg_deal_amount)}</p>
              </div>
              <div>
                <p className="text-xs text-foreground/50">Средняя комиссия</p>
                <p className="mt-1 text-2xl font-bold text-gold">{formatMoney(data.avg_commission)}</p>
              </div>
            </div>

            <h3 className="mb-3 mt-6 text-xs font-semibold uppercase tracking-wide text-foreground/50">По странам</h3>
            <SimplePieChart data={data.by_direction.map((row) => ({ label: row.direction, value: row.count }))} />
          </div>

          {data.commission_by_manager && (
            <div className="rounded-2xl border border-black/5 bg-white p-5">
              <h2 className="mb-4 text-sm font-semibold text-navy">Комиссия по менеджерам</h2>
              {data.commission_by_manager.length === 0 ? (
                <p className="text-sm text-foreground/40">Нет закрытых заявок за этот месяц</p>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-foreground/50">
                    <tr>
                      <th className="pb-2 font-medium">Менеджер</th>
                      <th className="pb-2 font-medium">Сделок</th>
                      <th className="pb-2 font-medium">Комиссия</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.commission_by_manager.map((row) => (
                      <tr key={row.manager_id} className="border-t border-black/5">
                        <td className="py-2 text-navy">{row.manager_name}</td>
                        <td className="py-2 text-foreground/70">{row.deals}</td>
                        <td className="py-2 font-semibold text-gold">{formatMoney(row.commission)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}


        </div>
      )}
    </div>
  );
}
