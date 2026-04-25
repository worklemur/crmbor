import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { DateField } from "../components/DateField";
import {
  apiFetch,
  type BookingAdminRow,
  type BookingsListResponse,
  type MeetingSlot,
  type SlotBulkResult,
} from "../api/client";

function startOfWeekMonday(d: Date): Date {
  const x = new Date(d);
  const day = x.getDay();
  const diff = day === 0 ? -6 : 1 - day;
  x.setDate(x.getDate() + diff);
  x.setHours(0, 0, 0, 0);
  return x;
}

function addDays(d: Date, n: number): Date {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

function pad(n: number) {
  return n < 10 ? `0${n}` : `${n}`;
}

function dayKeyLocal(iso: string): string {
  const d = new Date(iso);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function toYMD(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function combineDateTime(d: Date, hm: string): Date {
  const [h, m] = hm.split(":").map((x) => Number(x) || 0);
  const x = new Date(d);
  x.setHours(h, m, 0, 0);
  return x;
}

const weekdayShort = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];

export default function CalendarPage() {
  const qc = useQueryClient();
  const [view, setView] = useState<"list" | "week">("list");
  const [weekAnchor, setWeekAnchor] = useState(() => startOfWeekMonday(new Date()));

  const [filterFrom, setFilterFrom] = useState<Date | undefined>(undefined);
  const [filterTo, setFilterTo] = useState<Date | undefined>(undefined);

  const [slotDayStart, setSlotDayStart] = useState<Date | undefined>(undefined);
  const [slotTimeStart, setSlotTimeStart] = useState("10:00");
  const [slotDayEnd, setSlotDayEnd] = useState<Date | undefined>(undefined);
  const [slotTimeEnd, setSlotTimeEnd] = useState("11:00");

  const [bulkMode, setBulkMode] = useState<"week" | "month" | "range">("week");
  const [bulkAnchor, setBulkAnchor] = useState<Date | undefined>(() => new Date());
  const [bulkRangeStart, setBulkRangeStart] = useState<Date | undefined>(undefined);
  const [bulkRangeEnd, setBulkRangeEnd] = useState<Date | undefined>(undefined);
  const [bulkDurationPreset, setBulkDurationPreset] = useState<"30" | "60" | "120" | "custom">("60");
  const [bulkCustomMinutes, setBulkCustomMinutes] = useState(45);
  const [bulkWorkStart, setBulkWorkStart] = useState("09:00");
  const [bulkWorkEnd, setBulkWorkEnd] = useState("18:00");
  const [bulkWeekends, setBulkWeekends] = useState(false);
  const [bulkCapacity, setBulkCapacity] = useState(1);
  const [bulkTz, setBulkTz] = useState("Europe/Moscow");
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [slotAttendeesModalId, setSlotAttendeesModalId] = useState<number | null>(null);

  const weekFromIso = useMemo(() => weekAnchor.toISOString(), [weekAnchor]);
  const weekToIso = useMemo(() => {
    const end = addDays(weekAnchor, 7);
    end.setHours(23, 59, 59, 999);
    return end.toISOString();
  }, [weekAnchor]);

  const listQueryFrom = useMemo(() => {
    if (view === "week") return weekFromIso;
    if (filterFrom) {
      const d = new Date(filterFrom);
      d.setHours(0, 0, 0, 0);
      return d.toISOString();
    }
    return "";
  }, [view, weekFromIso, filterFrom]);

  const listQueryTo = useMemo(() => {
    if (view === "week") return weekToIso;
    if (filterTo) {
      const d = new Date(filterTo);
      d.setHours(23, 59, 59, 999);
      return d.toISOString();
    }
    return "";
  }, [view, weekToIso, filterTo]);

  const q = useQuery({
    queryKey: ["slots", listQueryFrom, listQueryTo, view],
    queryFn: () => {
      const p = new URLSearchParams();
      if (listQueryFrom) p.set("from", listQueryFrom);
      if (listQueryTo) p.set("to", listQueryTo);
      return apiFetch<MeetingSlot[]>(`/api/admin/slots?${p.toString()}`);
    },
  });

  const bookingsQ = useQuery({
    queryKey: ["bookings"],
    queryFn: () => apiFetch<BookingsListResponse>("/api/admin/bookings?limit=50&skip=0&sort=created_at&order=desc"),
  });

  const slotBookingsQ = useQuery({
    queryKey: ["slot-bookings", slotAttendeesModalId],
    queryFn: () =>
      apiFetch<BookingAdminRow[]>(`/api/admin/slots/${slotAttendeesModalId}/bookings`),
    enabled: slotAttendeesModalId !== null,
  });

  const mut = useMutation({
    mutationFn: () => {
      if (!slotDayStart || !slotDayEnd) throw new Error("Выберите даты начала и конца слота");
      const sa = combineDateTime(slotDayStart, slotTimeStart);
      const ea = combineDateTime(slotDayEnd, slotTimeEnd);
      if (ea <= sa) throw new Error("Конец слота должен быть позже начала");
      return apiFetch<MeetingSlot>("/api/admin/slots", {
        method: "POST",
        body: JSON.stringify({
          starts_at: sa.toISOString(),
          ends_at: ea.toISOString(),
          capacity: 1,
        }),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["slots"] });
      qc.invalidateQueries({ queryKey: ["bookings"] });
    },
  });

  const bulkMut = useMutation({
    mutationFn: () => {
      const minutes =
        bulkDurationPreset === "custom"
          ? bulkCustomMinutes
          : Number(bulkDurationPreset);
      if (!Number.isFinite(minutes) || minutes < 5 || minutes > 480) {
        throw new Error("Интервал 5–480 минут");
      }
      const body: Record<string, unknown> = {
        mode: bulkMode,
        slot_duration_minutes: minutes,
        workday_start: bulkWorkStart,
        workday_end: bulkWorkEnd,
        include_weekends: bulkWeekends,
        capacity: bulkCapacity,
        timezone: bulkTz,
      };
      if (bulkMode === "range") {
        if (!bulkRangeStart || !bulkRangeEnd) throw new Error("Укажите даты диапазона");
        body.range_start = toYMD(bulkRangeStart);
        body.range_end = toYMD(bulkRangeEnd);
      } else {
        if (!bulkAnchor) throw new Error("Укажите опорную дату");
        body.anchor_date = toYMD(bulkAnchor);
      }
      return apiFetch<SlotBulkResult>("/api/admin/slots/bulk", {
        method: "POST",
        body: JSON.stringify(body),
      });
    },
    onSuccess: (res) => {
      setBulkMessage(`Создано слотов: ${res.created}, пропущено (пересечение): ${res.skipped}`);
      qc.invalidateQueries({ queryKey: ["slots"] });
      qc.invalidateQueries({ queryKey: ["bookings"] });
    },
    onError: () => setBulkMessage(null),
  });

  const slotsByDay = useMemo(() => {
    const m = new Map<string, MeetingSlot[]>();
    if (!q.data) return m;
    for (const s of q.data) {
      const k = dayKeyLocal(s.starts_at);
      const arr = m.get(k) ?? [];
      arr.push(s);
      m.set(k, arr);
    }
    for (const arr of m.values()) {
      arr.sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime());
    }
    return m;
  }, [q.data]);

  const weekDays = useMemo(() => Array.from({ length: 7 }, (_, i) => addDays(weekAnchor, i)), [weekAnchor]);

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold text-zinc-900">Календарь слотов</h1>
      <p className="mt-1 text-sm text-zinc-500">Свободные места = capacity минус подтверждённые брони.</p>

      <div className="mt-4 flex flex-wrap gap-2">
        <button
          type="button"
          className={`rounded-lg px-3 py-1.5 text-sm ${view === "list" ? "bg-stone-800 text-white" : "border border-zinc-200 bg-white"}`}
          onClick={() => setView("list")}
        >
          Список
        </button>
        <button
          type="button"
          className={`rounded-lg px-3 py-1.5 text-sm ${view === "week" ? "bg-stone-800 text-white" : "border border-zinc-200 bg-white"}`}
          onClick={() => setView("week")}
        >
          Неделя
        </button>
      </div>

      {view === "week" && (
        <section className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
          <button
            type="button"
            className="rounded border border-zinc-200 px-2 py-1 text-sm"
            onClick={() => setWeekAnchor((w) => addDays(w, -7))}
          >
            ←
          </button>
          <span className="text-sm text-zinc-700">
            {weekDays[0].toLocaleDateString("ru-RU")} — {weekDays[6].toLocaleDateString("ru-RU")}
          </span>
          <button
            type="button"
            className="rounded border border-zinc-200 px-2 py-1 text-sm"
            onClick={() => setWeekAnchor((w) => addDays(w, 7))}
          >
            →
          </button>
          <button
            type="button"
            className="text-sm text-stone-600 underline"
            onClick={() => setWeekAnchor(startOfWeekMonday(new Date()))}
          >
            Текущая неделя
          </button>
          <div className="w-full max-w-xs">
            <DateField label="Неделя с (понедельник)" value={weekAnchor} onChange={(d) => d && setWeekAnchor(startOfWeekMonday(d))} />
          </div>
        </section>
      )}

      {view === "list" && (
        <section className="mt-6 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
          <h2 className="text-sm font-semibold text-zinc-700">Фильтр по датам</h2>
          <div className="mt-2 flex flex-wrap gap-4">
            <DateField label="С даты" value={filterFrom} onChange={setFilterFrom} />
            <DateField label="По дату" value={filterTo} onChange={setFilterTo} />
          </div>
          <p className="mt-2 text-xs text-zinc-500">Включены целые календарные дни (00:00–23:59 локально).</p>
        </section>
      )}

      <section className="mt-6 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-zinc-700">Сгенерировать слоты</h2>
        <p className="mt-1 text-xs text-zinc-500">
          Неделя/месяц: период со <strong>следующего дня</strong> после опорной даты (7 или 30 дней). Диапазон — с
          range_start по range_end включительно. Пересечения с уже открытыми слотами пропускаются.
        </p>
        <div className="mt-3 flex flex-wrap gap-3">
          <select
            className="rounded border border-zinc-200 px-2 py-1.5 text-sm"
            value={bulkMode}
            onChange={(e) => setBulkMode(e.target.value as "week" | "month" | "range")}
          >
            <option value="week">Неделя (7 дней со следующего дня)</option>
            <option value="month">Месяц (30 дней со следующего дня)</option>
            <option value="range">Свой диапазон дат</option>
          </select>
          {bulkMode !== "range" ? (
            <div className="w-44">
              <DateField label="Опорная дата" value={bulkAnchor} onChange={setBulkAnchor} />
            </div>
          ) : (
            <div className="flex flex-wrap gap-4">
              <DateField label="С" value={bulkRangeStart} onChange={setBulkRangeStart} />
              <DateField label="По" value={bulkRangeEnd} onChange={setBulkRangeEnd} />
            </div>
          )}
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-4 text-sm">
          <span className="text-zinc-600">Интервал:</span>
          <label className="flex items-center gap-1">
            <input
              type="radio"
              name="dur"
              checked={bulkDurationPreset === "30"}
              onChange={() => setBulkDurationPreset("30")}
            />
            30 мин
          </label>
          <label className="flex items-center gap-1">
            <input
              type="radio"
              name="dur"
              checked={bulkDurationPreset === "60"}
              onChange={() => setBulkDurationPreset("60")}
            />
            1 ч
          </label>
          <label className="flex items-center gap-1">
            <input
              type="radio"
              name="dur"
              checked={bulkDurationPreset === "120"}
              onChange={() => setBulkDurationPreset("120")}
            />
            2 ч
          </label>
          <label className="flex items-center gap-1">
            <input
              type="radio"
              name="dur"
              checked={bulkDurationPreset === "custom"}
              onChange={() => setBulkDurationPreset("custom")}
            />
            своё (мин)
            <input
              type="number"
              min={5}
              max={480}
              className="w-16 rounded border border-zinc-200 px-1"
              value={bulkCustomMinutes}
              disabled={bulkDurationPreset !== "custom"}
              onChange={(e) => setBulkCustomMinutes(Number(e.target.value))}
            />
          </label>
        </div>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="text-xs text-zinc-600">
            Рабочий день с
            <input
              type="time"
              className="ml-1 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={bulkWorkStart}
              onChange={(e) => setBulkWorkStart(e.target.value)}
            />
          </label>
          <label className="text-xs text-zinc-600">
            по
            <input
              type="time"
              className="ml-1 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={bulkWorkEnd}
              onChange={(e) => setBulkWorkEnd(e.target.value)}
            />
          </label>
          <label className="flex items-center gap-2 text-sm text-zinc-700">
            <input type="checkbox" checked={bulkWeekends} onChange={(e) => setBulkWeekends(e.target.checked)} />
            Включать субботу и воскресенье
          </label>
          <label className="text-xs text-zinc-600">
            Ёмкость
            <input
              type="number"
              min={1}
              max={50}
              className="ml-1 w-14 rounded border border-zinc-200 px-1"
              value={bulkCapacity}
              onChange={(e) => setBulkCapacity(Number(e.target.value))}
            />
          </label>
          <label className="text-xs text-zinc-600">
            Часовой пояс
            <select
              className="ml-1 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={bulkTz}
              onChange={(e) => setBulkTz(e.target.value)}
            >
              <option value="Europe/Moscow">Europe/Moscow</option>
              <option value="Europe/Kyiv">Europe/Kyiv</option>
              <option value="UTC">UTC</option>
            </select>
          </label>
          <button
            type="button"
            disabled={bulkMut.isPending}
            className="rounded-lg bg-indigo-800 px-4 py-1.5 text-sm text-white disabled:opacity-40"
            onClick={() => {
              setBulkMessage(null);
              bulkMut.mutate();
            }}
          >
            Сгенерировать
          </button>
        </div>
        {bulkMessage && <p className="mt-2 text-sm text-emerald-800">{bulkMessage}</p>}
        {bulkMut.isError && <p className="mt-2 text-sm text-red-600">{(bulkMut.error as Error).message}</p>}
      </section>

      <section className="mt-6 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-zinc-700">Создать один слот</h2>
        <div className="mt-2 flex flex-wrap items-end gap-4">
          <DateField label="Дата начала" value={slotDayStart} onChange={setSlotDayStart} />
          <label className="text-xs text-zinc-600">
            Время начала
            <input
              type="time"
              className="ml-1 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={slotTimeStart}
              onChange={(e) => setSlotTimeStart(e.target.value)}
            />
          </label>
          <DateField label="Дата конца" value={slotDayEnd} onChange={setSlotDayEnd} />
          <label className="text-xs text-zinc-600">
            Время конца
            <input
              type="time"
              className="ml-1 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={slotTimeEnd}
              onChange={(e) => setSlotTimeEnd(e.target.value)}
            />
          </label>
          <button
            type="button"
            disabled={mut.isPending}
            className="rounded-lg bg-emerald-800 px-4 py-1.5 text-sm text-white disabled:opacity-40"
            onClick={() => mut.mutate()}
          >
            Создать
          </button>
        </div>
        {mut.isError && <p className="mt-2 text-sm text-red-600">{(mut.error as Error).message}</p>}
      </section>

      {view === "week" && q.data && (
        <section className="mt-8 overflow-x-auto">
          <h2 className="text-sm font-semibold text-zinc-700">Сетка недели</h2>
          <div className="mt-2 grid min-w-[720px] grid-cols-7 gap-2">
            {weekDays.map((day, idx) => {
              const k = `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
              const slots = slotsByDay.get(k) ?? [];
              return (
                <div key={k} className="rounded-lg border border-zinc-200 bg-white p-2 text-xs">
                  <div className="font-semibold text-zinc-800">
                    {weekdayShort[idx]} {day.getDate()}.{pad(day.getMonth() + 1)}
                  </div>
                  <ul className="mt-2 space-y-1 text-zinc-600">
                    {slots.map((s) => (
                      <li key={s.id} className="flex items-center justify-between gap-1 font-mono">
                        <span>
                          {new Date(s.starts_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })} —{" "}
                          {s.booked}/{s.capacity}
                        </span>
                        {s.booked > 0 && (
                          <button
                            type="button"
                            className="shrink-0 text-[11px] font-sans text-indigo-700 underline"
                            onClick={() => setSlotAttendeesModalId(s.id)}
                          >
                            кто
                          </button>
                        )}
                      </li>
                    ))}
                    {slots.length === 0 && <li className="text-zinc-400">нет слотов</li>}
                  </ul>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {view === "list" && (
        <section className="mt-8">
          <h2 className="text-sm font-semibold text-zinc-700">Слоты</h2>
          {q.isLoading && <p className="mt-2 text-zinc-500">Загрузка…</p>}
          {q.data && (
            <div className="mt-2 overflow-x-auto rounded-lg border border-zinc-200 bg-white">
              <table className="min-w-full text-left text-sm">
                <thead className="border-b border-zinc-100 bg-zinc-50 text-xs uppercase text-zinc-500">
                  <tr>
                    <th className="px-3 py-2">id</th>
                    <th className="px-3 py-2">начало</th>
                    <th className="px-3 py-2">конец</th>
                    <th className="px-3 py-2">мест</th>
                    <th className="px-3 py-2">занято</th>
                    <th className="px-3 py-2">статус</th>
                    <th className="px-3 py-2">записи</th>
                  </tr>
                </thead>
                <tbody>
                  {q.data.map((s) => (
                    <tr key={s.id} className="border-b border-zinc-50">
                      <td className="px-3 py-2 font-mono">{s.id}</td>
                      <td className="px-3 py-2">{s.starts_at}</td>
                      <td className="px-3 py-2">{s.ends_at}</td>
                      <td className="px-3 py-2">{s.capacity}</td>
                      <td className="px-3 py-2">{s.booked}</td>
                      <td className="px-3 py-2">{s.status}</td>
                      <td className="px-3 py-2">
                        {s.booked > 0 ? (
                          <button
                            type="button"
                            className="text-sm text-indigo-800 underline"
                            onClick={() => setSlotAttendeesModalId(s.id)}
                          >
                            Кто записан
                          </button>
                        ) : (
                          <span className="text-zinc-400">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      <section className="mt-8">
        <h2 className="text-sm font-semibold text-zinc-700">Последние брони</h2>
        {bookingsQ.data && (
          <ul className="mt-2 space-y-1 font-mono text-xs text-zinc-700">
            {bookingsQ.data.items.map((b) => (
              <li key={b.id}>
                #{b.id} slot={b.slot_id} user={b.user_id} {b.status}{" "}
                {b.slot_starts_at ?? b.created_at ?? ""}
              </li>
            ))}
          </ul>
        )}
      </section>

      {slotAttendeesModalId !== null && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
          role="presentation"
          onClick={() => setSlotAttendeesModalId(null)}
        >
          <div
            className="max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-xl border border-zinc-200 bg-white p-5 shadow-xl"
            role="dialog"
            aria-labelledby="slot-bookings-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-2">
              <h2 id="slot-bookings-title" className="text-lg font-semibold text-zinc-900">
                Записи на слот #{slotAttendeesModalId}
              </h2>
              <button
                type="button"
                className="rounded border border-zinc-200 px-2 py-0.5 text-sm text-zinc-600 hover:bg-zinc-50"
                onClick={() => setSlotAttendeesModalId(null)}
              >
                Закрыть
              </button>
            </div>
            {slotBookingsQ.isLoading && <p className="mt-4 text-sm text-zinc-500">Загрузка…</p>}
            {slotBookingsQ.isError && (
              <p className="mt-4 text-sm text-red-600">{(slotBookingsQ.error as Error).message}</p>
            )}
            {slotBookingsQ.data && slotBookingsQ.data.length === 0 && (
              <p className="mt-4 text-sm text-zinc-500">Нет подтверждённых записей.</p>
            )}
            {slotBookingsQ.data && slotBookingsQ.data.length > 0 && (
              <ul className="mt-4 space-y-3 border-t border-zinc-100 pt-4 text-sm">
                {slotBookingsQ.data.map((b) => (
                  <li key={b.id} className="rounded-lg border border-zinc-100 bg-zinc-50/80 px-3 py-2">
                    <div className="font-mono text-xs text-zinc-500">бронь #{b.id}</div>
                    <div className="mt-1">
                      <Link className="text-indigo-900 underline" to={`/users/${b.user_id}`}>
                        Пользователь #{b.user_id}
                      </Link>
                    </div>
                    <div className="mt-0.5 font-mono text-xs text-zinc-700">
                      tg {b.telegram_id}
                      {b.username ? ` @${b.username}` : ""}
                    </div>
                    <div className="mt-1 text-xs text-zinc-600">статус: {b.status}</div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
