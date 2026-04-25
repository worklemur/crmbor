import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch, type TrafficChannel } from "../api/client";

export default function ChannelsPage() {
  const qc = useQueryClient();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");

  const q = useQuery({
    queryKey: ["channels"],
    queryFn: () => apiFetch<TrafficChannel[]>("/api/admin/channels"),
  });
  const statsQ = useQuery({
    queryKey: ["channels-stats"],
    queryFn: () => apiFetch<{ id: number; code: string; name: string; users_first_touch: number }[]>(
      "/api/admin/channels/stats"
    ),
  });

  const mut = useMutation({
    mutationFn: () =>
      apiFetch<TrafficChannel>("/api/admin/channels", {
        method: "POST",
        body: JSON.stringify({ code, name, description: desc || null }),
      }),
    onSuccess: () => {
      setCode("");
      setName("");
      setDesc("");
      qc.invalidateQueries({ queryKey: ["channels"] });
      qc.invalidateQueries({ queryKey: ["channels-stats"] });
    },
  });

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold text-zinc-900">Каналы трафика</h1>
      <p className="mt-1 text-sm text-zinc-500">
        Ссылка для бота: <span className="font-mono">https://t.me/&lt;бот&gt;?start=КОД</span> — код как в таблице.
      </p>

      <section className="mt-8 rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-zinc-700">Новый канал</h2>
        <div className="mt-3 flex flex-wrap gap-3">
          <input
            className="rounded-lg border border-zinc-200 px-2 py-1.5 text-sm"
            placeholder="code (латиница)"
            value={code}
            onChange={(e) => setCode(e.target.value)}
          />
          <input
            className="min-w-[12rem] rounded-lg border border-zinc-200 px-2 py-1.5 text-sm"
            placeholder="Название"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <input
            className="min-w-[14rem] flex-1 rounded-lg border border-zinc-200 px-2 py-1.5 text-sm"
            placeholder="Описание"
            value={desc}
            onChange={(e) => setDesc(e.target.value)}
          />
          <button
            type="button"
            disabled={mut.isPending || !code.trim() || !name.trim()}
            className="rounded-lg bg-stone-800 px-4 py-1.5 text-sm text-white disabled:opacity-40"
            onClick={() => mut.mutate()}
          >
            Добавить
          </button>
        </div>
        {mut.isError && <p className="mt-2 text-sm text-red-600">{(mut.error as Error).message}</p>}
      </section>

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <div>
          <h2 className="text-sm font-semibold text-zinc-700">Справочник</h2>
          {q.isLoading && <p className="mt-2 text-zinc-500">Загрузка…</p>}
          {q.data && (
            <ul className="mt-2 space-y-2 text-sm">
              {q.data.map((c) => (
                <li key={c.id} className="rounded-lg border border-zinc-100 bg-white px-3 py-2">
                  <span className="font-mono text-stone-800">{c.code}</span> — {c.name}{" "}
                  {!c.is_active ? <span className="text-amber-700">(выкл)</span> : null}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h2 className="text-sm font-semibold text-zinc-700">Первый заход по каналу</h2>
          {statsQ.data && (
            <ul className="mt-2 space-y-2 text-sm">
              {statsQ.data.map((s) => (
                <li key={s.id} className="rounded-lg border border-zinc-100 bg-white px-3 py-2">
                  <span className="font-mono">{s.code}</span>: {s.users_first_touch} пользователей
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
