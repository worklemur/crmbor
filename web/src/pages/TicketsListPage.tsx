import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { apiFetch, type Ticket } from "../api/client";

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    open: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
    in_progress: "bg-amber-50 text-amber-900 ring-amber-600/20",
    closed: "bg-zinc-100 text-zinc-600 ring-zinc-500/10",
  };
  const cls = map[status] || map.closed;
  const label =
    status === "open" ? "Открыта" : status === "in_progress" ? "В работе" : status === "closed" ? "Закрыта" : status;
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cls}`}>
      {label}
    </span>
  );
}

export default function TicketsListPage() {
  const [searchParams] = useSearchParams();
  const [status, setStatus] = useState("");
  const [userId, setUserId] = useState(() => searchParams.get("user_id") ?? "");
  const [fromDate, setFromDate] = useState("");

  useEffect(() => {
    setUserId(searchParams.get("user_id") ?? "");
  }, [searchParams]);

  const qs = useMemo(() => {
    const p = new URLSearchParams();
    p.set("limit", "100");
    if (status) p.set("status", status);
    if (userId.trim()) p.set("user_id", userId.trim());
    if (fromDate) p.set("from_date", fromDate);
    return p.toString();
  }, [status, userId, fromDate]);

  const q = useQuery({
    queryKey: ["tickets", qs],
    queryFn: () => apiFetch<Ticket[]>(`/api/tickets?${qs}`),
    refetchInterval: 4000,
  });

  return (
    <div className="mx-auto max-w-4xl p-8">
      <header className="mb-10">
        <h1 className="text-3xl font-semibold tracking-tight">Заявки</h1>
        <p className="mt-1 text-sm text-zinc-500">Фильтры и пагинация через API; обновление каждые 4 с</p>
      </header>

      <div className="mb-8 flex flex-wrap items-end gap-4 rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm">
        <label className="text-xs font-medium text-zinc-500">
          Статус
          <select
            className="mt-1 block rounded-lg border border-zinc-200 bg-zinc-50 px-2 py-1.5 text-sm"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="">Все</option>
            <option value="open">open</option>
            <option value="in_progress">in_progress</option>
            <option value="closed">closed</option>
          </select>
        </label>
        <label className="text-xs font-medium text-zinc-500">
          user_id
          <input
            type="number"
            className="mt-1 block w-28 rounded-lg border border-zinc-200 bg-zinc-50 px-2 py-1.5 text-sm"
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
            placeholder="—"
          />
        </label>
        <label className="text-xs font-medium text-zinc-500">
          С даты
          <input
            type="date"
            className="mt-1 block rounded-lg border border-zinc-200 bg-zinc-50 px-2 py-1.5 text-sm"
            value={fromDate}
            onChange={(e) => setFromDate(e.target.value)}
          />
        </label>
      </div>

      {q.isLoading && <p className="text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="text-red-600">{(q.error as Error).message}</p>}

      {q.data && (
        <ul className="space-y-3">
          {q.data.map((t) => (
            <li key={t.id}>
              <Link
                to={`/tickets/${t.id}`}
                className="flex items-center justify-between gap-4 rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm transition hover:border-stone-300 hover:shadow"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-zinc-400">#{t.id}</span>
                    <StatusBadge status={t.status} />
                    <span className="font-mono text-xs text-zinc-400">v{t.version}</span>
                    <span className="text-xs text-zinc-500">
                      tg {t.requester_telegram_id}
                      {t.requester_username ? ` @${t.requester_username}` : ""}
                    </span>
                    {t.assignee_telegram_id != null && (
                      <span className="text-xs text-amber-800">исполнитель {t.assignee_telegram_id}</span>
                    )}
                  </div>
                  <p className="mt-1 truncate font-medium text-zinc-900">{t.title}</p>
                  <p className="text-xs text-zinc-400">
                    {new Date(t.updated_at).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" })}
                  </p>
                </div>
                <span className="text-zinc-300">→</span>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {q.data?.length === 0 && <p className="text-zinc-500">Нет заявок по фильтру.</p>}
    </div>
  );
}
