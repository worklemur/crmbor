import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch, type AdminUserListResponse } from "../api/client";

export default function UsersListPage() {
  const [skip, setSkip] = useState(0);
  const limit = 20;
  const [q, setQ] = useState("");

  const qs = useMemo(() => {
    const p = new URLSearchParams();
    p.set("skip", String(skip));
    p.set("limit", String(limit));
    if (q.trim()) p.set("q", q.trim());
    return p.toString();
  }, [skip, q]);

  const query = useQuery({
    queryKey: ["admin-users", qs],
    queryFn: () => apiFetch<AdminUserListResponse>(`/api/admin/users?${qs}`),
  });

  const total = query.data?.total ?? 0;
  const canPrev = skip > 0;
  const canNext = skip + limit < total;

  return (
    <div className="mx-auto max-w-4xl p-8">
      <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">Пользователи</h1>
      <p className="mt-1 text-sm text-zinc-500">
        Учётные записи из PostgreSQL (взаимодействие с ботом / REST). Поиск по @username или numeric telegram id.
      </p>

      <div className="mt-6 flex flex-wrap items-end gap-3">
        <label className="text-xs font-medium text-zinc-500">
          Поиск
          <input
            className="mt-1 block rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setSkip(0);
            }}
            placeholder="username или telegram id"
          />
        </label>
      </div>

      {query.isLoading && <p className="mt-8 text-zinc-500">Загрузка…</p>}
      {query.isError && <p className="mt-8 text-red-600">{(query.error as Error).message}</p>}

      {query.data && (
        <>
          <p className="mt-4 text-sm text-zinc-600">
            Всего: <span className="font-mono">{query.data.total}</span>
          </p>
          <div className="mt-4 overflow-x-auto rounded-2xl border border-zinc-200 bg-white shadow-sm">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-zinc-100 bg-zinc-50 text-xs uppercase text-zinc-500">
                <tr>
                  <th className="px-4 py-3">id</th>
                  <th className="px-4 py-3">telegram_id</th>
                  <th className="px-4 py-3">username</th>
                  <th className="px-4 py-3">открытых заявок</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody>
                {query.data.items.map((u) => (
                  <tr key={u.id} className="border-b border-zinc-50 last:border-0">
                    <td className="px-4 py-3 font-mono text-zinc-600">{u.id}</td>
                    <td className="px-4 py-3 font-mono">{u.telegram_id}</td>
                    <td className="px-4 py-3">{u.username ? `@${u.username}` : "—"}</td>
                    <td className="px-4 py-3">{u.open_tickets_count}</td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/users/${u.id}`}
                        className="text-stone-700 underline hover:text-stone-900"
                      >
                        карточка
                      </Link>
                      {" · "}
                      <Link
                        to={`/tickets?user_id=${u.id}`}
                        className="text-stone-700 underline hover:text-stone-900"
                      >
                        заявки
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-6 flex items-center gap-4">
            <button
              type="button"
              disabled={!canPrev}
              className="rounded-lg border border-zinc-200 bg-white px-4 py-2 text-sm disabled:opacity-40"
              onClick={() => setSkip((s) => Math.max(0, s - limit))}
            >
              Назад
            </button>
            <button
              type="button"
              disabled={!canNext}
              className="rounded-lg border border-zinc-200 bg-white px-4 py-2 text-sm disabled:opacity-40"
              onClick={() => setSkip((s) => s + limit)}
            >
              Вперёд
            </button>
          </div>
        </>
      )}
    </div>
  );
}
