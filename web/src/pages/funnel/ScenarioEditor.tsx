import { useState } from "react";
import {
  NODE_TYPE_OPTIONS,
  defaultPayload,
  uniqueNodeKey,
  type ScenarioNodeForm,
} from "./scenarioDefaults";

function nextKeys(nodes: ScenarioNodeForm[], except?: string): string[] {
  const s = new Set(nodes.map((n) => n.node_key.trim()).filter(Boolean));
  if (except) s.delete(except);
  return Array.from(s).sort();
}

function NextSelect({
  label,
  value,
  keys,
  onChange,
}: {
  label: string;
  value: string;
  keys: string[];
  onChange: (v: string) => void;
}) {
  return (
    <label className="block text-xs text-zinc-600">
      {label}
      <select
        className="mt-0.5 block w-full max-w-xs rounded border border-zinc-200 px-2 py-1 text-sm"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        <option value="">— нет —</option>
        {keys.map((k) => (
          <option key={k} value={k}>
            {k}
          </option>
        ))}
      </select>
    </label>
  );
}

type CardProps = {
  index: number;
  node: ScenarioNodeForm;
  nodes: ScenarioNodeForm[];
  keysForNext: string[];
  onPatch: (patch: Partial<ScenarioNodeForm>) => void;
  onPatchPayload: (fn: (p: Record<string, unknown>) => Record<string, unknown>) => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onDuplicate: () => void;
  onRemove: () => void;
};

function NodeCard({
  index,
  node,
  nodes,
  keysForNext,
  onPatch,
  onPatchPayload,
  onMoveUp,
  onMoveDown,
  onDuplicate,
  onRemove,
}: CardProps) {
  const p = node.payload;
  const choices = (p.choices as { id?: string; label?: string; next?: string }[] | undefined) ?? [];
  const links = (p.links as { text?: string; url?: string }[] | undefined) ?? [];
  const delays = (p.delays_days as number[] | undefined) ?? [1, 3, 7];
  const messages = (p.messages as string[] | undefined) ?? [];

  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-zinc-500">#{index + 1}</span>
          <input
            className="w-40 rounded border border-zinc-200 px-2 py-1 font-mono text-sm"
            value={node.node_key}
            onChange={(e) => onPatch({ node_key: e.target.value })}
          />
          <select
            className="rounded border border-zinc-200 px-2 py-1 text-sm"
            value={node.type}
            onChange={(e) => {
              const t = e.target.value;
              onPatch({ type: t, payload: defaultPayload(t) });
            }}
          >
            {NODE_TYPE_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-wrap gap-1">
          <button type="button" className="rounded border px-2 py-0.5 text-xs" onClick={onMoveUp} disabled={index === 0}>
            Вверх
          </button>
          <button
            type="button"
            className="rounded border px-2 py-0.5 text-xs"
            onClick={onMoveDown}
            disabled={index >= nodes.length - 1}
          >
            Вниз
          </button>
          <button type="button" className="rounded border px-2 py-0.5 text-xs" onClick={onDuplicate}>
            Дублировать
          </button>
          <button type="button" className="rounded border border-red-200 px-2 py-0.5 text-xs text-red-700" onClick={onRemove}>
            Удалить
          </button>
        </div>
      </div>

      <div className="mt-3 space-y-3 text-sm">
        {node.type === "message" && (
          <>
            <label className="block text-xs text-zinc-600">
              Текст
              <textarea
                className="mt-0.5 w-full max-w-2xl rounded border border-zinc-200 p-2 text-sm"
                rows={2}
                value={String(p.text ?? "")}
                onChange={(e) => onPatchPayload((x) => ({ ...x, text: e.target.value }))}
              />
            </label>
            <NextSelect
              label="Следующая нода (next)"
              value={String(p.next ?? "")}
              keys={keysForNext}
              onChange={(v) => onPatchPayload((x) => ({ ...x, next: v }))}
            />
          </>
        )}

        {node.type === "question_text" && (
          <>
            <label className="block text-xs text-zinc-600">
              Текст вопроса
              <textarea
                className="mt-0.5 w-full max-w-2xl rounded border border-zinc-200 p-2 text-sm"
                rows={2}
                value={String(p.text ?? "")}
                onChange={(e) => onPatchPayload((x) => ({ ...x, text: e.target.value }))}
              />
            </label>
            <NextSelect
              label="Следующая нода (обязательно)"
              value={String(p.next ?? "")}
              keys={keysForNext}
              onChange={(v) => onPatchPayload((x) => ({ ...x, next: v }))}
            />
          </>
        )}

        {node.type === "question" && (
          <>
            <label className="block text-xs text-zinc-600">
              Текст вопроса
              <textarea
                className="mt-0.5 w-full max-w-2xl rounded border border-zinc-200 p-2 text-sm"
                rows={2}
                value={String(p.text ?? "")}
                onChange={(e) => onPatchPayload((x) => ({ ...x, text: e.target.value }))}
              />
            </label>
            <div className="space-y-2">
              <div className="text-xs font-medium text-zinc-700">Варианты ответа</div>
              {choices.map((c, ci) => (
                <div key={ci} className="flex flex-wrap items-end gap-2 rounded border border-zinc-100 p-2">
                  <label className="text-xs">
                    id
                    <input
                      className="mt-0.5 block w-24 rounded border px-1 font-mono text-xs"
                      value={String(c.id ?? "")}
                      onChange={(e) => {
                        const next = choices.map((row, j) =>
                          j === ci ? { ...row, id: e.target.value } : row
                        );
                        onPatchPayload((x) => ({ ...x, choices: next }));
                      }}
                    />
                  </label>
                  <label className="text-xs">
                    Подпись
                    <input
                      className="mt-0.5 block w-40 rounded border px-1 text-xs"
                      value={String(c.label ?? "")}
                      onChange={(e) => {
                        const next = choices.map((row, j) =>
                          j === ci ? { ...row, label: e.target.value } : row
                        );
                        onPatchPayload((x) => ({ ...x, choices: next }));
                      }}
                    />
                  </label>
                  <NextSelect
                    label="next"
                    value={String(c.next ?? "")}
                    keys={keysForNext}
                    onChange={(v) => {
                      const next = choices.map((row, j) => (j === ci ? { ...row, next: v } : row));
                      onPatchPayload((x) => ({ ...x, choices: next }));
                    }}
                  />
                  <button
                    type="button"
                    className="text-xs text-red-600"
                    onClick={() => {
                      const next = choices.filter((_, j) => j !== ci);
                      onPatchPayload((x) => ({ ...x, choices: next.length ? next : [{ id: "a", label: "A", next: "" }] }));
                    }}
                  >
                    Удалить вариант
                  </button>
                </div>
              ))}
              <button
                type="button"
                className="text-xs text-stone-700 underline"
                onClick={() =>
                  onPatchPayload((x) => ({
                    ...x,
                    choices: [...choices, { id: `opt_${choices.length + 1}`, label: "Новый", next: "" }],
                  }))
                }
              >
                + вариант
              </button>
            </div>
          </>
        )}

        {node.type === "show_links" && (
          <>
            <label className="block text-xs text-zinc-600">
              Текст
              <textarea
                className="mt-0.5 w-full max-w-2xl rounded border border-zinc-200 p-2 text-sm"
                rows={2}
                value={String(p.text ?? "")}
                onChange={(e) => onPatchPayload((x) => ({ ...x, text: e.target.value }))}
              />
            </label>
            {links.map((link, li) => (
              <div key={li} className="flex flex-wrap gap-2">
                <input
                  className="w-32 rounded border px-1 text-xs"
                  placeholder="Текст кнопки"
                  value={String(link.text ?? "")}
                  onChange={(e) => {
                    const nl = links.map((row, j) => (j === li ? { ...row, text: e.target.value } : row));
                    onPatchPayload((x) => ({ ...x, links: nl }));
                  }}
                />
                <input
                  className="min-w-[12rem] flex-1 rounded border px-1 font-mono text-xs"
                  placeholder="https://…"
                  value={String(link.url ?? "")}
                  onChange={(e) => {
                    const nl = links.map((row, j) => (j === li ? { ...row, url: e.target.value } : row));
                    onPatchPayload((x) => ({ ...x, links: nl }));
                  }}
                />
                <button
                  type="button"
                  className="text-xs text-red-600"
                  onClick={() =>
                    onPatchPayload((x) => ({
                      ...x,
                      links: links.filter((_, j) => j !== li).length
                        ? links.filter((_, j) => j !== li)
                        : [{ text: "Ссылка", url: "" }],
                    }))
                  }
                >
                  Удалить
                </button>
              </div>
            ))}
            <button
              type="button"
              className="text-xs underline"
              onClick={() => onPatchPayload((x) => ({ ...x, links: [...links, { text: "", url: "" }] }))}
            >
              + ссылка
            </button>
            <NextSelect
              label="Следующая нода"
              value={String(p.next ?? "")}
              keys={keysForNext}
              onChange={(v) => onPatchPayload((x) => ({ ...x, next: v }))}
            />
          </>
        )}

        {node.type === "schedule_followups" && (
          <>
            <div className="text-xs text-zinc-600">Дни и тексты (по одному в строке, дни — числа)</div>
            <label className="block text-xs">
              Дни через запятую
              <input
                className="mt-0.5 block w-full max-w-md rounded border px-2 py-1 font-mono text-xs"
                value={delays.join(", ")}
                onChange={(e) => {
                  const parts = e.target.value.split(/[\s,]+/).map((s) => Number(s)).filter((n) => Number.isFinite(n));
                  onPatchPayload((x) => ({ ...x, delays_days: parts.length ? parts : [1] }));
                }}
              />
            </label>
            <label className="block text-xs">
              Сообщения (по одному в строке, столько же сколько дней)
              <textarea
                className="mt-0.5 w-full max-w-2xl rounded border p-2 font-mono text-xs"
                rows={4}
                value={messages.join("\n")}
                onChange={(e) => {
                  const lines = e.target.value.split("\n");
                  onPatchPayload((x) => ({ ...x, messages: lines }));
                }}
              />
            </label>
            <NextSelect
              label="После напоминаний (next)"
              value={String(p.next ?? "")}
              keys={keysForNext}
              onChange={(v) => onPatchPayload((x) => ({ ...x, next: v }))}
            />
          </>
        )}

        {node.type === "offer_booking" && (
          <>
            <label className="block text-xs text-zinc-600">
              Текст
              <textarea
                className="mt-0.5 w-full max-w-2xl rounded border p-2 text-sm"
                rows={2}
                value={String(p.text ?? "")}
                onChange={(e) => onPatchPayload((x) => ({ ...x, text: e.target.value }))}
              />
            </label>
            <NextSelect
              label="После записи (next)"
              value={String(p.next ?? "")}
              keys={keysForNext}
              onChange={(v) => onPatchPayload((x) => ({ ...x, next: v }))}
            />
          </>
        )}

        {node.type === "end" && (
          <label className="block text-xs text-zinc-600">
            Финальный текст
            <textarea
              className="mt-0.5 w-full max-w-2xl rounded border p-2 text-sm"
              rows={2}
              value={String(p.text ?? "")}
              onChange={(e) => onPatchPayload((x) => ({ ...x, text: e.target.value }))}
            />
          </label>
        )}
      </div>
    </div>
  );
}

type EditorProps = {
  nodes: ScenarioNodeForm[];
  onChange: (next: ScenarioNodeForm[]) => void;
};

export function ScenarioEditor({ nodes, onChange }: EditorProps) {
  const [addSelectReset, setAddSelectReset] = useState(0);
  const keysForNext = nextKeys(nodes);

  const patchIndex = (i: number, patch: Partial<ScenarioNodeForm>) => {
    onChange(nodes.map((n, idx) => (idx === i ? { ...n, ...patch } : n)));
  };

  const patchPayload = (i: number, fn: (p: Record<string, unknown>) => Record<string, unknown>) => {
    onChange(
      nodes.map((n, idx) => {
        if (idx !== i) return n;
        return { ...n, payload: fn({ ...(n.payload || {}) }) };
      })
    );
  };

  const moveUp = (i: number) => {
    if (i <= 0) return;
    const n = [...nodes];
    [n[i - 1], n[i]] = [n[i], n[i - 1]];
    onChange(n.map((row, idx) => ({ ...row, sort_order: idx })));
  };

  const moveDown = (i: number) => {
    if (i >= nodes.length - 1) return;
    const n = [...nodes];
    [n[i], n[i + 1]] = [n[i + 1], n[i]];
    onChange(n.map((row, idx) => ({ ...row, sort_order: idx })));
  };

  const duplicate = (i: number) => {
    const cur = nodes[i];
    const keys = nodes.map((x) => x.node_key.trim());
    const nk = uniqueNodeKey(keys);
    const copy: ScenarioNodeForm = {
      ...cur,
      node_key: nk,
      payload: JSON.parse(JSON.stringify(cur.payload)),
      sort_order: nodes.length,
    };
    onChange([...nodes.slice(0, i + 1), copy, ...nodes.slice(i + 1)].map((row, idx) => ({ ...row, sort_order: idx })));
  };

  const remove = (i: number) => {
    if (!window.confirm("Удалить ноду? Проверьте ссылки next в других нодах.")) return;
    onChange(nodes.filter((_, idx) => idx !== i).map((row, idx) => ({ ...row, sort_order: idx })));
  };

  const addNode = (type: string) => {
    const keys = nodes.map((x) => x.node_key.trim());
    const nk = uniqueNodeKey(keys);
    onChange([
      ...nodes,
      {
        node_key: nk,
        type,
        payload: defaultPayload(type),
        sort_order: nodes.length,
      },
    ]);
  };

  return (
    <div className="space-y-4">
      {nodes.map((node, index) => (
        <NodeCard
          key={`${node.node_key}-${index}`}
          index={index}
          node={node}
          nodes={nodes}
          keysForNext={keysForNext.filter((k) => k !== node.node_key.trim())}
          onPatch={(patch) => patchIndex(index, patch)}
          onPatchPayload={(fn) => patchPayload(index, fn)}
          onMoveUp={() => moveUp(index)}
          onMoveDown={() => moveDown(index)}
          onDuplicate={() => duplicate(index)}
          onRemove={() => remove(index)}
        />
      ))}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm text-zinc-600">Добавить ноду:</span>
        <select
          key={addSelectReset}
          className="rounded border border-zinc-200 px-2 py-1 text-sm"
          defaultValue=""
          onChange={(e) => {
            const t = e.target.value;
            if (t) {
              addNode(t);
              setAddSelectReset((k) => k + 1);
            }
          }}
        >
          <option value="">Выберите тип…</option>
          {NODE_TYPE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
