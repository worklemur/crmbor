import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetch, type AdminDashboard } from "../api/client";

export default function DashboardPage() {
  const q = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: () => apiFetch<AdminDashboard>("/api/admin/dashboard"),
    refetchInterval: 8000,
  });

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">Обзор</h1>
      <p className="mt-1 text-sm text-zinc-500">Сводка по PostgreSQL и MongoDB за последние 24 часа</p>

      {q.isLoading && <p className="mt-8 text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="mt-8 text-red-600">{(q.error as Error).message}</p>}

      {q.data && (
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Link to="/users" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <StatCard label="Пользователей" value={q.data.users_count} />
          </Link>
          <Link to="/tickets" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <StatCard label="Заявок всего" value={q.data.tickets_total} />
          </Link>
          <Link to="/activity" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <StatCard label="Событий (Mongo) 24ч" value={q.data.last_24h.admin_events} sub="admin_events" />
          </Link>
          <Link to="/activity" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <StatCard label="Сообщений бота 24ч" value={q.data.last_24h.raw_messages} sub="raw_messages" />
          </Link>
          <Link to="/bot-log" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <StatCard label="Действий бота 24ч" value={q.data.last_24h.bot_events} sub="bot_events" />
          </Link>
          {q.data.funnel && (
            <Link to="/funnel" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
              <StatCard label="Активных воронок" value={q.data.funnel.active_lead_sessions} sub="lead_sessions" />
            </Link>
          )}
        </div>
      )}

      {q.data?.funnel && (
        <div className="mt-10 grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Воронка по шагу</h2>
            <p className="mt-1 text-xs text-zinc-400">Активные сессии (не завершены)</p>
            <ul className="mt-4 space-y-2 text-sm">
              {Object.entries(q.data.funnel.by_current_node).map(([k, v]) => (
                <li key={k} className="flex justify-between border-b border-zinc-50 py-1 last:border-0">
                  <span className="font-mono text-zinc-700">{k}</span>
                  <span className="font-mono text-zinc-900">{v}</span>
                </li>
              ))}
            </ul>
            {Object.keys(q.data.funnel.by_current_node).length === 0 && (
              <p className="mt-2 text-sm text-zinc-500">Нет активных сессий.</p>
            )}
          </div>
          <Link to="/channels" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Воронка по каналу</h2>
              <p className="mt-1 text-xs text-zinc-400">Активные лиды с привязкой к каналу</p>
              <ul className="mt-4 space-y-2 text-sm">
                {q.data.funnel.active_by_channel
                  .filter((c) => c.active_leads > 0)
                  .map((c) => (
                    <li key={c.id} className="flex justify-between border-b border-zinc-50 py-1 last:border-0">
                      <span className="text-zinc-700">
                        <span className="font-mono">{c.code}</span> {c.name}
                      </span>
                      <span className="font-mono text-zinc-900">{c.active_leads}</span>
                    </li>
                  ))}
              </ul>
              {q.data.funnel.active_by_channel.every((c) => c.active_leads === 0) && (
                <p className="mt-2 text-sm text-zinc-500">Нет активных лидов по каналам.</p>
              )}
            </div>
          </Link>
        </div>
      )}

      {q.data && (
        <div className="mt-10 grid gap-6 lg:grid-cols-2">
          <Link to="/tickets" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
            <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Заявки по статусу (SQL)</h2>
              <ul className="mt-4 space-y-2 text-sm">
                {Object.entries(q.data.tickets_by_status).map(([k, v]) => (
                  <li key={k} className="flex justify-between border-b border-zinc-50 py-1 last:border-0">
                    <span className="text-zinc-700">{k}</span>
                    <span className="font-mono text-zinc-900">{v}</span>
                  </li>
                ))}
              </ul>
            </div>
          </Link>
          {q.data.tickets_by_status_view && (
            <Link to="/tickets" className="block rounded-2xl transition hover:ring-2 hover:ring-stone-300">
              <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
                <h2 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">
                  VIEW v_ticket_dashboard
                </h2>
                <p className="mt-1 text-xs text-zinc-400">Та же агрегация через представление в PostgreSQL</p>
                <ul className="mt-4 space-y-2 text-sm">
                  {Object.entries(q.data.tickets_by_status_view).map(([k, v]) => (
                    <li key={k} className="flex justify-between border-b border-zinc-50 py-1 last:border-0">
                      <span className="text-zinc-700">{k}</span>
                      <span className="font-mono text-zinc-900">{v}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </Link>
          )}
        </div>
      )}

      <div className="mt-10 flex flex-wrap gap-4 text-sm">
        <Link to="/tickets" className="text-stone-700 underline hover:text-stone-900">
          Перейти к заявкам
        </Link>
        <Link to="/users" className="text-stone-700 underline hover:text-stone-900">
          Пользователи
        </Link>
        <Link to="/bot-log" className="text-stone-700 underline hover:text-stone-900">
          Лог бота
        </Link>
      </div>
    </div>
  );
}

function StatCard({ label, value, sub }: { label: string; value: number; sub?: string }) {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
      <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">{label}</div>
      <div className="mt-2 text-3xl font-semibold text-zinc-900">{value}</div>
      {sub && <div className="mt-1 text-xs text-zinc-400">{sub}</div>}
    </div>
  );
}
