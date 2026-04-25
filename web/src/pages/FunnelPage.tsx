import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { apiFetch, type ScenarioDetail, type ScenarioNode } from "../api/client";
import { ScenarioEditor } from "./funnel/ScenarioEditor";
import type { ScenarioNodeForm } from "./funnel/scenarioDefaults";

export default function FunnelPage() {
  const qc = useQueryClient();
  const [scenarioId, setScenarioId] = useState(1);
  const [nodes, setNodes] = useState<ScenarioNodeForm[]>([]);
  const [name, setName] = useState("");
  const [isDefault, setIsDefault] = useState(false);
  const [isActive, setIsActive] = useState(true);

  const listQ = useQuery({
    queryKey: ["scenarios"],
    queryFn: () =>
      apiFetch<{ id: number; name: string; is_default: boolean; is_active: boolean }[]>("/api/admin/scenarios"),
  });

  useEffect(() => {
    const rows = listQ.data;
    if (!rows?.length) return;
    if (rows.some((s) => s.id === scenarioId)) return;
    const def = rows.find((s) => s.is_default);
    setScenarioId(def?.id ?? rows[0].id);
  }, [listQ.data, scenarioId]);

  const detailQ = useQuery({
    queryKey: ["scenario", scenarioId],
    queryFn: () => apiFetch<ScenarioDetail>(`/api/admin/scenarios/${scenarioId}`),
    enabled: Number.isFinite(scenarioId) && scenarioId > 0,
  });

  useEffect(() => {
    if (detailQ.data) {
      setName(detailQ.data.name);
      setIsDefault(!!detailQ.data.is_default);
      setIsActive(detailQ.data.is_active !== false);
      const sorted = [...detailQ.data.nodes].sort((a, b) => a.sort_order - b.sort_order);
      setNodes(
        sorted.map((n, i) => ({
          node_key: n.node_key,
          type: n.type,
          payload: { ...(n.payload || {}) } as Record<string, unknown>,
          sort_order: i,
        }))
      );
    }
  }, [detailQ.data]);

  const saveMut = useMutation({
    mutationFn: async () => {
      const bodyNodes: ScenarioNode[] = nodes.map((n, i) => ({
        node_key: n.node_key.trim(),
        type: n.type,
        payload: n.payload,
        sort_order: i,
      }));
      return apiFetch<ScenarioDetail>(`/api/admin/scenarios/${scenarioId}`, {
        method: "PATCH",
        body: JSON.stringify({
          name: name || undefined,
          is_default: isDefault,
          is_active: isActive,
          nodes: bodyNodes,
        }),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["scenario", scenarioId] });
      qc.invalidateQueries({ queryKey: ["scenarios"] });
    },
  });

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch<{ id: number; name: string; is_default: boolean; is_active: boolean }>("/api/admin/scenarios", {
        method: "POST",
        body: JSON.stringify({ name: "Новый сценарий", is_default: false, is_active: true }),
      }),
    onSuccess: (row) => {
      setScenarioId(row.id);
      qc.invalidateQueries({ queryKey: ["scenarios"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: () =>
      apiFetch<{ status: string }>(`/api/admin/scenarios/${scenarioId}`, { method: "DELETE" }),
    onSuccess: async () => {
      const rows = await qc.fetchQuery({
        queryKey: ["scenarios"],
        queryFn: () =>
          apiFetch<{ id: number; name: string; is_default: boolean; is_active: boolean }[]>(
            "/api/admin/scenarios"
          ),
      });
      qc.invalidateQueries({ queryKey: ["scenario", scenarioId] });
      if (rows.length) setScenarioId(rows[0].id);
    },
  });

  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold text-zinc-900">Сценарий бота</h1>
      <p className="mt-1 text-sm text-zinc-500">
        Редактор нод без JSON: тексты, переходы next и варианты ответов. Сохранение проверяет граф на сервере.
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <label className="text-sm text-zinc-600">
          Сценарий
          <select
            className="ml-2 min-w-[14rem] rounded border border-zinc-200 px-2 py-1.5 text-sm"
            value={scenarioId}
            onChange={(e) => setScenarioId(Number(e.target.value))}
            disabled={!listQ.data?.length}
          >
            {(listQ.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                #{s.id} {s.name}
                {s.is_default ? " (default)" : ""}
                {!s.is_active ? " — выкл" : ""}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm"
          disabled={createMut.isPending}
          onClick={() => createMut.mutate()}
        >
          Создать сценарий
        </button>
        <button
          type="button"
          className="rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-sm text-red-800 disabled:opacity-40"
          disabled={deleteMut.isPending || !listQ.data?.length}
          onClick={() => {
            if (
              !window.confirm(
                "Удалить сценарий и связанные сессии воронки в БД? Сценарий по умолчанию удалить нельзя."
              )
            ) {
              return;
            }
            deleteMut.mutate();
          }}
        >
          Удалить
        </button>
      </div>

      <div className="mt-4 flex flex-wrap gap-6">
        <label className="flex items-center gap-2 text-sm text-zinc-700">
          <input type="checkbox" checked={isDefault} onChange={(e) => setIsDefault(e.target.checked)} />
          Сценарий по умолчанию
        </label>
        <label className="flex items-center gap-2 text-sm text-zinc-700">
          <input type="checkbox" checked={isActive} onChange={(e) => setIsActive(e.target.checked)} />
          Активен
        </label>
      </div>

      <label className="mt-6 block text-sm font-medium text-zinc-700">
        Название
        <input
          className="mt-1 w-full max-w-md rounded-lg border border-zinc-200 px-3 py-2 text-sm"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>

      <div className="mt-6">
        <h2 className="text-sm font-semibold text-zinc-800">Ноды сценария</h2>
        {detailQ.isLoading && <p className="mt-2 text-zinc-500">Загрузка…</p>}
        {!detailQ.isLoading && (
          <>
            {nodes.length === 0 && (
              <p className="mt-2 text-sm text-zinc-500">Нет нод — выберите тип и добавьте первую.</p>
            )}
            <ScenarioEditor nodes={nodes} onChange={setNodes} />
          </>
        )}
      </div>

      <button
        type="button"
        disabled={saveMut.isPending || nodes.length === 0}
        className="mt-6 rounded-lg bg-stone-800 px-4 py-2 text-sm text-white disabled:opacity-40"
        onClick={() => saveMut.mutate()}
      >
        Сохранить
      </button>
      {saveMut.isError && <p className="mt-2 text-sm text-red-600">{(saveMut.error as Error).message}</p>}
      {createMut.isError && <p className="mt-2 text-sm text-red-600">{(createMut.error as Error).message}</p>}
      {deleteMut.isError && <p className="mt-2 text-sm text-red-600">{(deleteMut.error as Error).message}</p>}
    </div>
  );
}
