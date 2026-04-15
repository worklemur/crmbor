import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { apiFetch, type AdminEventFiltersMeta, type MongoEventDoc } from "../api/client";

export default function ActivityPage() {
  const [eventType, setEventType] = useState("");
  const [op, setOp] = useState("");

  const metaQ = useQuery({
    queryKey: ["admin-event-filters"],
    queryFn: () => apiFetch<AdminEventFiltersMeta>("/api/admin/event-filters"),
    staleTime: 60_000,
  });

  const listUrl = useMemo(() => {
    const p = new URLSearchParams({ limit: "120" });
    if (eventType.trim()) p.set("type", eventType.trim());
    if (op.trim()) p.set("op", op.trim());
    return `/api/admin/events?${p.toString()}`;
  }, [eventType, op]);

  const q = useQuery({
    queryKey: ["admin-events", listUrl],
    queryFn: () => apiFetch<MongoEventDoc[]>(listUrl),
    refetchInterval: 6000,
  });

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">События (триггеры / фон)</h1>
      <p className="mt-1 text-sm text-zinc-500">Коллекция admin_events в MongoDB</p>

      <div className="mt-6 flex flex-wrap items-end gap-4 rounded-xl border border-zinc-200 bg-zinc-50/80 p-4">
        <label className="text-xs font-medium text-zinc-600">
          type
          <select
            className="mt-1 block min-w-[12rem] rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm"
            value={eventType}
            onChange={(e) => setEventType(e.target.value)}
          >
            <option value="">(все)</option>
            {(metaQ.data?.admin_event_types ?? []).map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs font-medium text-zinc-600">
          op
          <select
            className="mt-1 block min-w-[10rem] rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm"
            value={op}
            onChange={(e) => setOp(e.target.value)}
          >
            <option value="">(все)</option>
            {(metaQ.data?.admin_event_ops ?? []).map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50"
          onClick={() => {
            setEventType("");
            setOp("");
          }}
        >
          Сбросить
        </button>
      </div>

      {metaQ.isError && (
        <p className="mt-2 text-xs text-amber-700">Не удалось загрузить справочники фильтров</p>
      )}

      {q.isLoading && <p className="mt-8 text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="mt-8 text-red-600">{(q.error as Error).message}</p>}

      {q.data && (
        <ul className="mt-8 space-y-2">
          {q.data.map((e) => (
            <li
              key={e._id}
              className="rounded-xl border border-zinc-200 bg-white p-4 font-mono text-xs text-zinc-800 shadow-sm"
            >
              <pre className="whitespace-pre-wrap break-all">{JSON.stringify(e, null, 2)}</pre>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
