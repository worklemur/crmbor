import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, type Ticket, type TimelineItem, type TimelineResponse } from "../api/client";

function isConversationItem(it: TimelineItem): boolean {
  return (
    it.type === "comment" &&
    !it.internal &&
    (it.direction === "admin_to_user" || it.direction === "user_to_admin")
  );
}

const STATUSES = [
  { value: "open", label: "Открыта" },
  { value: "in_progress", label: "В работе" },
  { value: "closed", label: "Закрыта" },
];

function timelineLabel(it: TimelineItem): string {
  if (it.type === "status_change") {
    return `Статус: ${it.old_status ?? "—"} → ${it.new_status ?? "—"}`;
  }
  if (it.type === "comment") {
    const vis = it.internal ? "внутр." : "клиент";
    let tag = "";
    if (it.direction === "admin_to_user") {
      if (it.delivery_status === "sent") tag = " [Telegram: доставлено]";
      else if (it.delivery_status === "failed") tag = " [Telegram: ошибка]";
      else if (it.delivery_status === "pending") tag = " [Telegram: отправка…]";
    } else if (it.direction === "user_to_admin") {
      tag = " [ответ заявителя]";
    }
    return `Комментарий (${vis}, ${it.author_type ?? "—"}): ${(it.body ?? "").slice(0, 120)}${tag}`;
  }
  if (it.type === "bot_event") {
    return `Бот: ${it.action ?? "—"}`;
  }
  return it.type;
}

export default function TicketDetailPage() {
  const { id } = useParams();
  const ticketId = Number(id);
  const qc = useQueryClient();
  const [status, setStatus] = useState<string | null>(null);
  const [assignee, setAssignee] = useState<string>("");
  const [commentBody, setCommentBody] = useState("");
  const [commentInternal, setCommentInternal] = useState(false);
  const [notifyText, setNotifyText] = useState("");

  const q = useQuery({
    queryKey: ["ticket", ticketId],
    queryFn: () => apiFetch<Ticket>(`/api/tickets/${ticketId}`),
    enabled: Number.isFinite(ticketId),
    refetchInterval: 5000,
  });

  const tq = useQuery({
    queryKey: ["ticket-timeline", ticketId],
    queryFn: () => apiFetch<TimelineResponse>(`/api/tickets/${ticketId}/timeline`),
    enabled: Number.isFinite(ticketId),
    refetchInterval: 6000,
  });

  const mut = useMutation({
    mutationFn: async () => {
      const ticket = qc.getQueryData<Ticket>(["ticket", ticketId]);
      if (!ticket) throw new Error("no ticket");
      const body: Record<string, unknown> = { version: ticket.version };
      if (current !== ticket.status) body.status = current;
      const a = assignee.trim();
      if (a === "null") body.assignee_telegram_id = null;
      else if (a !== "") body.assignee_telegram_id = Number(a);
      return apiFetch<Ticket>(`/api/tickets/${ticketId}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
    },
    onSuccess: () => {
      setStatus(null);
      qc.invalidateQueries({ queryKey: ["ticket", ticketId] });
      qc.invalidateQueries({ queryKey: ["tickets"] });
      qc.invalidateQueries({ queryKey: ["ticket-timeline", ticketId] });
    },
  });

  const commentMut = useMutation({
    mutationFn: async () => {
      return apiFetch<{ id: number }>(`/api/tickets/${ticketId}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: commentBody, internal: commentInternal }),
      });
    },
    onSuccess: () => {
      setCommentBody("");
      qc.invalidateQueries({ queryKey: ["ticket-timeline", ticketId] });
    },
  });

  const notifyMut = useMutation({
    mutationFn: async () => {
      return apiFetch<{ id: number; delivery_status: string; telegram_message_id: number }>(
        `/api/tickets/${ticketId}/notify-user`,
        {
          method: "POST",
          body: JSON.stringify({ text: notifyText }),
        }
      );
    },
    onSuccess: () => {
      setNotifyText("");
      qc.invalidateQueries({ queryKey: ["ticket-timeline", ticketId] });
    },
  });

  if (!Number.isFinite(ticketId)) {
    return <p className="p-8 text-red-600">Некорректный id</p>;
  }

  const t = q.data;
  const current = status ?? t?.status ?? "open";

  const conversationItems = useMemo(() => {
    const items = tq.data?.items ?? [];
    return items.filter(isConversationItem);
  }, [tq.data?.items]);

  return (
    <div className="mx-auto max-w-2xl px-4 py-10">
      <Link to="/tickets" className="text-sm text-stone-600 hover:text-stone-800">
        ← К списку заявок
      </Link>

      {q.isLoading && <p className="mt-8 text-zinc-500">Загрузка…</p>}
      {q.isError && <p className="mt-8 text-red-600">{(q.error as Error).message}</p>}

      {t && (
        <article className="mt-8 rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm">
          <div className="flex items-start justify-between gap-4">
            <h1 className="text-2xl font-semibold tracking-tight">#{t.id}</h1>
            <div className="text-right text-xs text-zinc-500">
              <div>user_id {t.user_id}</div>
              <div className="mt-1 font-mono">версия {t.version}</div>
            </div>
          </div>
          <p className="mt-3 text-sm text-zinc-700">
            <span className="font-medium text-zinc-900">Заявитель:</span>{" "}
            <span className="font-mono">tg {t.requester_telegram_id}</span>
            {t.requester_username ? (
              <>
                {" "}
                <a
                  className="text-stone-700 underline"
                  href={`https://t.me/${t.requester_username}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  @{t.requester_username}
                </a>
              </>
            ) : null}
            {" · "}
            <Link to={`/users/${t.user_id}`} className="text-stone-600 underline">
              карточка пользователя
            </Link>
            {" · "}
            <Link to={`/tickets?user_id=${t.user_id}`} className="text-stone-600 underline">
              его заявки
            </Link>
          </p>
          <h2 className="mt-4 text-lg font-medium text-zinc-900">{t.title}</h2>
          <p className="mt-4 whitespace-pre-wrap text-sm leading-relaxed text-zinc-600">{t.body}</p>

          <div className="mt-8 border-t border-zinc-100 pt-8">
            <label className="mb-2 block text-xs font-medium uppercase tracking-wide text-zinc-500">Статус</label>
            <div className="flex flex-wrap items-center gap-3">
              <select
                className="rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm outline-none ring-stone-500/20 focus:ring-4"
                value={current}
                onChange={(e) => setStatus(e.target.value)}
              >
                {STATUSES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={mut.isPending || (current === t.status && assignee.trim() === "")}
                className="rounded-xl bg-stone-800 px-4 py-2 text-sm font-medium text-white shadow hover:bg-stone-700 disabled:opacity-40"
                onClick={() => mut.mutate()}
              >
                {mut.isPending ? "Сохранение…" : "Сохранить"}
              </button>
            </div>
            <label className="mt-4 block text-xs font-medium text-zinc-500">
              Исполнитель (telegram id, пусто — не менять, «null» — сброс)
              <input
                className="mt-1 w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm"
                value={assignee}
                onChange={(e) => setAssignee(e.target.value)}
                placeholder="например 123456789"
              />
            </label>
            {mut.isError && <p className="mt-2 text-sm text-red-600">{(mut.error as Error).message}</p>}
            <p className="mt-4 text-xs text-zinc-400">
              Сохранение с неверной версией вернёт 409 (заявку изменили в другом окне). Статусы проверяются триггером
              в PostgreSQL.
            </p>
          </div>

          <div className="mt-10 border-t border-zinc-100 pt-8">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">
              Сообщение заявителю в Telegram
            </h3>
            <p className="mt-1 text-xs text-zinc-400">
              Текст уйдёт в личку с префиксом «По вашей заявке #{t.id}…». Заявитель может ответить reply на это
              сообщение или написать в боте:{" "}
              <span className="font-mono">/reply {t.id} текст</span>.
            </p>
            <textarea
              className="mt-2 w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm"
              rows={3}
              value={notifyText}
              onChange={(e) => setNotifyText(e.target.value)}
              placeholder="Текст для пользователя…"
            />
            <button
              type="button"
              disabled={notifyMut.isPending || !notifyText.trim()}
              className="mt-3 rounded-xl bg-emerald-800 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-40"
              onClick={() => notifyMut.mutate()}
            >
              {notifyMut.isPending ? "Отправка…" : "Отправить в Telegram"}
            </button>
            {notifyMut.isError && (
              <p className="mt-2 text-sm text-red-600">{(notifyMut.error as Error).message}</p>
            )}
          </div>

          <div className="mt-10 border-t border-zinc-100 pt-8">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Внутренний комментарий</h3>
            <textarea
              className="mt-2 w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm"
              rows={3}
              value={commentBody}
              onChange={(e) => setCommentBody(e.target.value)}
              placeholder="Текст комментария…"
            />
            <label className="mt-2 flex items-center gap-2 text-sm text-zinc-600">
              <input
                type="checkbox"
                checked={commentInternal}
                onChange={(e) => setCommentInternal(e.target.checked)}
              />
              Внутренний (не уходит пользователю в Telegram)
            </label>
            <button
              type="button"
              disabled={commentMut.isPending || !commentBody.trim()}
              className="mt-3 rounded-xl bg-zinc-800 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:opacity-40"
              onClick={() => commentMut.mutate()}
            >
              {commentMut.isPending ? "Отправка…" : "Добавить комментарий"}
            </button>
            {commentMut.isError && (
              <p className="mt-2 text-sm text-red-600">{(commentMut.error as Error).message}</p>
            )}
          </div>
        </article>
      )}

      {tq.data && conversationItems.length > 0 && (
        <section className="mt-10 rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">
            Переписка с заявителем
          </h3>
          <p className="mt-1 text-xs text-zinc-400">
            Исходящие в Telegram и ответы заявителя (включая /reply и reply в личке).
          </p>
          <ul className="mt-4 space-y-3">
            {conversationItems.map((it, i) => {
              const outgoing = it.direction === "admin_to_user";
              const failed = it.delivery_status === "failed";
              const pending = it.delivery_status === "pending";
              return (
                <li
                  key={`conv-${it.id ?? i}-${it.at}`}
                  className={`flex ${outgoing ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[92%] rounded-2xl border px-4 py-3 text-sm shadow-sm ${
                      outgoing
                        ? "border-emerald-200 bg-emerald-50 text-emerald-950"
                        : "border-sky-200 bg-sky-50 text-sky-950"
                    }`}
                  >
                    <div className="mb-1 flex flex-wrap items-center gap-2 text-[10px] font-semibold uppercase tracking-wide text-zinc-500">
                      <span>{outgoing ? "Админ → Telegram" : "Заявитель → админ"}</span>
                      {outgoing && it.delivery_status === "sent" ? (
                        <span className="rounded bg-emerald-200/80 px-1.5 py-0.5 text-emerald-900">доставлено</span>
                      ) : null}
                      {outgoing && pending ? (
                        <span className="rounded bg-amber-200/80 px-1.5 py-0.5 text-amber-900">отправка</span>
                      ) : null}
                      {outgoing && failed ? (
                        <span className="rounded bg-red-200/80 px-1.5 py-0.5 text-red-900">ошибка</span>
                      ) : null}
                      <span className="font-mono font-normal normal-case text-zinc-400">{it.at ?? ""}</span>
                    </div>
                    <p className="whitespace-pre-wrap leading-relaxed text-zinc-800">{it.body ?? ""}</p>
                    {failed && it.delivery_error ? (
                      <p className="mt-2 text-xs text-red-700">{it.delivery_error}</p>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {tq.data && (
        <section className="mt-10 rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-zinc-500">Таймлайн</h3>
          <p className="mt-1 text-xs text-zinc-400">Аудит PostgreSQL, комментарии и события бота (Mongo)</p>
          <ul className="mt-4 space-y-2 text-sm">
            {tq.data.items.map((it, i) => (
              <li key={`${it.type}-${i}-${it.at}`} className="border-b border-zinc-50 py-2 last:border-0">
                <span className="font-mono text-xs text-zinc-400">{it.at ?? "—"}</span>
                <div className="text-zinc-800">{timelineLabel(it)}</div>
                {it.type === "comment" && it.delivery_status === "failed" && it.delivery_error ? (
                  <p className="mt-1 text-xs text-red-600">{it.delivery_error}</p>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
