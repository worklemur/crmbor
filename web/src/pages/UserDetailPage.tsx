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
            <div>
              <dt className="text-zinc-500">Первый /start payload</dt>
              <dd className="font-mono text-xs">
                {q.data.user.first_start_payload ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-zinc-500">Канал первого захода</dt>
              <dd>
                {q.data.funnel?.first_channel ? (
                  <span>
                    <span className="font-mono">{q.data.funnel.first_channel.code}</span> —{" "}
                    {q.data.funnel.first_channel.name}{" "}
                    <span className="text-zinc-400">#{q.data.funnel.first_channel.id}</span>
                  </span>
                ) : q.data.user.first_channel_id != null ? (
                  <span>id {q.data.user.first_channel_id} (канал не найден)</span>
                ) : (
                  "—"
                )}
              </dd>
            </div>
          </dl>

          {q.data.funnel && (
            <div className="mt-8 rounded-xl border border-stone-200 bg-stone-50/50 p-4">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-600">Воронка</h2>
              {q.data.funnel.active_session ? (
                <dl className="mt-3 space-y-2 text-sm">
                  <div>
                    <dt className="text-zinc-500">Активная сессия</dt>
                    <dd className="font-mono">#{q.data.funnel.active_session.id}</dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Сценарий</dt>
                    <dd>
                      {q.data.funnel.active_session.scenario_name ?? "—"}{" "}
                      <span className="text-zinc-400">#{q.data.funnel.active_session.scenario_id}</span>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Текущий шаг (node_key)</dt>
                    <dd className="font-mono">{q.data.funnel.active_session.current_node_key}</dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Канал сессии</dt>
                    <dd>
                      {q.data.funnel.active_session.channel_code
                        ? `${q.data.funnel.active_session.channel_code} — ${q.data.funnel.active_session.channel_name ?? ""}`
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Ответы (context)</dt>
                    <dd>
                      <pre className="mt-1 max-h-40 overflow-auto rounded bg-white p-2 text-xs">
                        {JSON.stringify(q.data.funnel.active_session.context, null, 2)}
                      </pre>
                    </dd>
                  </div>
                </dl>
              ) : (
                <p className="mt-2 text-sm text-zinc-500">Нет активной сессии воронки.</p>
              )}
              {q.data.funnel.recent_sessions.length > 0 && (
                <details className="mt-4 text-sm">
                  <summary className="cursor-pointer text-zinc-600">История сессий ({q.data.funnel.recent_sessions.length})</summary>
                  <ul className="mt-2 space-y-2 font-mono text-xs text-zinc-700">
                    {q.data.funnel.recent_sessions.map((s) => (
                      <li key={s.id}>
                        #{s.id} {s.scenario_name ?? ""} step={s.current_node_key}
                        {s.completed_at ? ` завершена ${s.completed_at}` : " активна"}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          )}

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
