import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { apiFetch, type AdminEventFiltersMeta, type MongoEventDoc } from "../api/client";

export default function BotLogPage() {
  const [action, setAction] = useState("");

  const metaQ = useQuery({
    queryKey: ["admin-event-filters"],
    queryFn: () => apiFetch<AdminEventFiltersMeta>("/api/admin/event-filters"),
    staleTime: 60_000,
  });

  const listUrl = useMemo(() => {
    const p = new URLSearchParams({ limit: "120" });
    if (action.trim()) p.set("action", action.trim());
    return `/api/admin/bot-events?${p.toString()}`;
  }, [action]);

  const q = useQuery({
    queryKey: ["bot-events", listUrl],
    queryFn: () => apiFetch<MongoEventDoc[]>(listUrl),
    refetchInterval: 5000,
  });

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">Лог бота</h1>
      <p className="mt-1 text-sm text-zinc-500">/start, заявки, callback-кнопки, /reply</p>

      <div className="mt-6 flex flex-wrap items-end gap-4 rounded-xl border border-zinc-200 bg-zinc-50/80 p-4">
        <label className="text-xs font-medium text-zinc-600">
          action
          <select
            className="mt-1 block min-w-[14rem] rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm"
            value={action}
            onChange={(e) => setAction(e.target.value)}
          >
            <option value="">(все)</option>
            {(metaQ.data?.bot_actions ?? []).map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm text-zinc-700 hover:bg-zinc-50"
          onClick={() => setAction("")}
        >
          Сбросить
        </button>
      </div>

      {q.isLoading && <p className="mt-8 text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="mt-8 text-red-600">{(q.error as Error).message}</p>}

      {q.data && (
        <ul className="mt-8 space-y-2">
          {q.data.map((e) => (
            <li
              key={e._id}
              className="rounded-xl border border-zinc-200 bg-white p-4 text-sm text-zinc-800 shadow-sm"
            >
              <div className="font-medium text-stone-800">{(e as { action?: string }).action ?? "—"}</div>
              <div className="mt-1 text-xs text-zinc-500">
                user: {(e as { user_telegram_id?: number }).user_telegram_id ?? "—"} ·{" "}
                {String((e as { created_at?: string }).created_at ?? "")}
              </div>
              <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-all font-mono text-xs text-zinc-600">
                {JSON.stringify((e as { meta?: unknown }).meta ?? {}, null, 2)}
              </pre>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
