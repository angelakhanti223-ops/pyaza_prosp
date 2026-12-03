"use client";
import {useEffect, useState} from "react";
import {fetchRoutine, saveRoutine, moscowToday, type RoutineData} from "@/lib/dailyRoutineApi";

export default function DailyOfficeRoutine() {
  const [day, setDay] = useState(moscowToday);
  const [data, setData] = useState<RoutineData | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let active = true;
    fetchRoutine(day).then(d => {if(active){setData(d);setError("");}}).catch(e => {if(active)setError(e.message);});
    return () => {active = false;};
  }, [day, reload]);
  const changeDay = (value: string) => {if(value){setDay(value);setData(null);setError("");}};
  async function save(code: string, progress: number) {
    const selected = day;setSaving(true);setError("");
    try {const d = await saveRoutine(selected,code,progress);setData(d);}
    catch(e){setError(e instanceof Error ? e.message : "Ошибка сохранения");}
    finally {setSaving(false);}
  }
  const done = data?.tasks.filter(t => t.progress >= t.target).length ?? 0;
  return <section className="rounded-[28px] border border-black/5 bg-white p-5 shadow-sm sm:p-7">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-lg font-bold text-navy">Задачи на каждый день</h2><p className="mt-1 text-sm text-foreground/60">Общий план офиса · {done} из 4 выполнено</p></div><div className="flex flex-wrap gap-2"><label className="text-sm">Дата<input aria-label="Дата ежедневных задач" type="date" value={day} disabled={saving} onChange={e=>changeDay(e.target.value)} className="ml-2 rounded-xl border border-black/10 px-3 py-2" /></label><button className="rounded-xl bg-blue-light px-3 py-2 text-sm text-blue" disabled={saving} onClick={()=>changeDay(moscowToday())}>Сегодня</button></div></div>
    <p className="mt-3 text-xs text-foreground/50">На каждую дату — свой список. Отметки сохраняются и видны сотрудникам офиса.</p>
    {error && <div role="alert" className="mt-4 text-sm text-red-600">{error} <button className="underline" onClick={()=>setReload(x=>x+1)}>Обновить</button></div>}
    {!data && !error && <p className="mt-5 text-sm">Загрузка задач…</p>}
    <div className="mt-4 grid gap-3 sm:grid-cols-2">{data?.tasks.map(task=><div key={task.code} className={`flex min-w-0 items-center gap-3 rounded-2xl border p-4 ${task.progress>=task.target ? "border-green-200 bg-green-50" : "border-black/5 bg-slate-50"}`}>
      {task.target === 1 ? <input type="checkbox" aria-label={task.title} checked={task.progress===1} disabled={saving} onChange={e=>save(task.code,e.target.checked?1:0)} className="h-5 w-5 shrink-0 accent-blue" /> : <span className="shrink-0 rounded-xl bg-white px-2 py-1 text-sm font-bold text-blue">{task.progress}/3</span>}
      <div className="min-w-0 flex-1"><p className={`text-sm font-semibold text-navy ${task.progress>=task.target?"line-through opacity-60":""}`}>{task.title}</p>{task.updated_by && <p className="mt-1 text-xs text-foreground/50">Отметил(а): {task.updated_by}</p>}
      {task.target===3 && <div className="mt-2 flex gap-2"><button aria-label="Уменьшить число клиентов" className="h-11 w-11 rounded-xl border bg-white" disabled={saving||task.progress===0} onClick={()=>save(task.code,task.progress-1)}>−</button><button aria-label="Добавить одного клиента" className="rounded-xl bg-blue px-3 py-2 text-sm text-white disabled:opacity-40" disabled={saving||task.progress===3} onClick={()=>save(task.code,task.progress+1)}>+1 клиент</button></div>}</div>
    </div>)}</div><p role="status" className="mt-3 min-h-5 text-xs text-foreground/50">{saving ? "Сохраняем…" : data ? "Сохранено" : ""}</p>
  </section>;
}
