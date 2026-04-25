import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { DateField } from "../components/DateField";
import { apiFetch, type BookingsListResponse } from "../api/client";

function toDayIso(d: Date): string {
  const x = new Date(d);
  x.setHours(0, 0, 0, 0);
  return x.toISOString();
}

function toDayEndIso(d: Date): string {
  const x = new Date(d);
  x.setHours(23, 59, 59, 999);
  return x.toISOString();
}

export default function BookingsPage() {
  const [slotFrom, setSlotFrom] = useState<Date | undefined>(undefined);
  const [slotTo, setSlotTo] = useState<Date | undefined>(undefined);
  const [slotId, setSlotId] = useState("");
  const [userId, setUserId] = useState("");
  const [status, setStatus] = useState<"confirmed" | "cancelled" | "all">("confirmed");
  const [sort, setSort] = useState<"slot_starts_at" | "created_at">("slot_starts_at");
  const [order, setOrder] = useState<"asc" | "desc">("asc");
  const [skip, setSkip] = useState(0);
  const pageSize = 30;

  const queryString = useMemo(() => {
    const p = new URLSearchParams();
    p.set("limit", String(pageSize));
    p.set("skip", String(skip));
    p.set("sort", sort);
    p.set("order", order);
    p.set("status", status);
    if (slotFrom) p.set("slot_starts_from", toDayIso(slotFrom));
    if (slotTo) p.set("slot_starts_to", toDayEndIso(slotTo));
    const sid = slotId.trim();
    if (sid && /^\d+$/.test(sid)) p.set("slot_id", sid);
    const uid = userId.trim();
    if (uid && /^\d+$/.test(uid)) p.set("user_id", uid);
    return p.toString();
  }, [slotFrom, slotTo, slotId, userId, status, sort, order, skip]);

  const q = useQuery({
    queryKey: ["bookings-admin", queryString],
    queryFn: () => apiFetch<BookingsListResponse>(`/api/admin/bookings?${queryString}`),
  });

  const totalPages = q.data ? Math.max(1, Math.ceil(q.data.total / pageSize)) : 1;
  const page = Math.floor(skip / pageSize) + 1;

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold text-zinc-900">Записи на слоты</h1>
      <p className="mt-1 text-sm text-zinc-500">
        Фильтры по времени начала слота (диапазон дат), по id слота и пользователя. Сортировка по времени слота или
        дате создания брони.
      </p>

      <section className="mt-6 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap gap-4">
          <DateField label="Слот с даты" value={slotFrom} onChange={setSlotFrom} />
          <DateField label="Слот по дату" value={slotTo} onChange={setSlotTo} />
          <label className="text-xs text-zinc-600">
            ID слота
            <input
              className="mt-0.5 block w-24 rounded border border-zinc-200 px-2 py-1 font-mono text-sm"
              value={slotId}
              onChange={(e) => setSlotId(e.target.value)}
              placeholder="опц."
            />
          </label>
          <label className="text-xs text-zinc-600">
            ID пользователя (CRM)
            <input
              className="mt-0.5 block w-24 rounded border border-zinc-200 px-2 py-1 font-mono text-sm"
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              placeholder="опц."
            />
          </label>
          <label className="text-xs text-zinc-600">
            Статус брони
            <select
              className="mt-0.5 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={status}
              onChange={(e) => setStatus(e.target.value as typeof status)}
            >
              <option value="confirmed">confirmed</option>
              <option value="cancelled">cancelled</option>
              <option value="all">все</option>
            </select>
          </label>
          <label className="text-xs text-zinc-600">
            Сортировка
            <select
              className="mt-0.5 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={sort}
              onChange={(e) => setSort(e.target.value as typeof sort)}
            >
              <option value="slot_starts_at">по времени слота</option>
              <option value="created_at">по дате брони</option>
            </select>
          </label>
          <label className="text-xs text-zinc-600">
            Порядок
            <select
              className="mt-0.5 block rounded border border-zinc-200 px-2 py-1 text-sm"
              value={order}
              onChange={(e) => setOrder(e.target.value as typeof order)}
            >
              <option value="desc">убыв.</option>
              <option value="asc">возр.</option>
            </select>
          </label>
        </div>
      </section>

      {q.isLoading && <p className="mt-6 text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="mt-6 text-red-600">{(q.error as Error).message}</p>}

      {q.data && (
        <>
          <p className="mt-4 text-sm text-zinc-600">
            Всего записей: <span className="font-mono">{q.data.total}</span> (страница {page} из {totalPages})
          </p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              className="rounded border border-zinc-200 px-3 py-1 text-sm disabled:opacity-40"
              disabled={skip <= 0}
              onClick={() => setSkip((s) => Math.max(0, s - pageSize))}
            >
              Назад
            </button>
            <button
              type="button"
              className="rounded border border-zinc-200 px-3 py-1 text-sm disabled:opacity-40"
              disabled={skip + pageSize >= q.data.total}
              onClick={() => setSkip((s) => s + pageSize)}
            >
              Вперёд
            </button>
          </div>
          <div className="mt-4 overflow-x-auto rounded-lg border border-zinc-200 bg-white">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-zinc-100 bg-zinc-50 text-xs uppercase text-zinc-500">
                <tr>
                  <th className="px-3 py-2">бронь</th>
                  <th className="px-3 py-2">слот</th>
                  <th className="px-3 py-2">начало слота</th>
                  <th className="px-3 py-2">конец слота</th>
                  <th className="px-3 py-2">пользователь</th>
                  <th className="px-3 py-2">статус</th>
                  <th className="px-3 py-2">создана</th>
                </tr>
              </thead>
              <tbody>
                {q.data.items.map((b) => (
                  <tr key={b.id} className="border-b border-zinc-50">
                    <td className="px-3 py-2 font-mono">#{b.id}</td>
                    <td className="px-3 py-2 font-mono">{b.slot_id}</td>
                    <td className="px-3 py-2 font-mono text-xs">{b.slot_starts_at ?? "—"}</td>
                    <td className="px-3 py-2 font-mono text-xs">{b.slot_ends_at ?? "—"}</td>
                    <td className="px-3 py-2">
                      <Link className="text-stone-800 underline" to={`/users/${b.user_id}`}>
                        user #{b.user_id}
                      </Link>
                      <div className="font-mono text-xs text-zinc-600">
                        tg {b.telegram_id}
                        {b.username ? ` @${b.username}` : ""}
                      </div>
                    </td>
                    <td className="px-3 py-2">{b.status}</td>
                    <td className="px-3 py-2 font-mono text-xs">{b.created_at ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {q.data.items.length === 0 && <p className="mt-4 text-sm text-zinc-500">Нет записей по фильтру.</p>}
        </>
      )}
    </div>
  );
}
