import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { apiFetch, type AdminUserDetailResponse } from "../api/client";

export default function UserDetailPage() {
  const { id } = useParams();
  const userId = Number(id);

  const q = useQuery({
    queryKey: ["admin-user", userId],
    queryFn: () => apiFetch<AdminUserDetailResponse>(`/api/admin/users/${userId}`),
    enabled: Number.isFinite(userId),
  });

  if (!Number.isFinite(userId)) {
    return <p className="p-8 text-red-600">Некорректный id</p>;
  }

  return (
    <div className="mx-auto max-w-3xl p-8">
      <Link to="/users" className="text-sm text-stone-600 hover:text-stone-800">
        ← К списку пользователей
      </Link>

      {q.isLoading && <p className="mt-8 text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="mt-8 text-red-600">{(q.error as Error).message}</p>}

      {q.data && (
        <div className="mt-8 rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          <h1 className="text-xl font-semibold">Пользователь #{q.data.user.id}</h1>
          <dl className="mt-4 space-y-2 text-sm">
            <div>
              <dt className="text-zinc-500">Telegram ID</dt>
              <dd className="font-mono">{q.data.user.telegram_id}</dd>
            </div>
            <div>
              <dt className="text-zinc-500">Username</dt>
              <dd>{q.data.user.username ? `@${q.data.user.username}` : "—"}</dd>
            </div>
            <div>
              <dt className="text-zinc-500">Открытых заявок (счётчик)</dt>
              <dd>{q.data.user.open_tickets_count}</dd>
            </div>
          </dl>
          <h2 className="mt-8 text-sm font-semibold uppercase tracking-wide text-zinc-500">
            Последние заявки
          </h2>
          <ul className="mt-3 space-y-2">
            {q.data.tickets.map((t) => (
              <li key={t.id}>
                <Link
                  to={`/tickets/${t.id}`}
                  className="text-stone-800 underline hover:text-stone-950"
                >
                  #{t.id}
                </Link>{" "}
                <span className="text-zinc-500">{t.status}</span> — {t.title.slice(0, 80)}
              </li>
            ))}
          </ul>
          {q.data.tickets.length === 0 && <p className="mt-2 text-sm text-zinc-500">Заявок нет.</p>}
        </div>
      )}
    </div>
  );
}
