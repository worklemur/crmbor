import type { ScenarioNode } from "../../api/client";

/** Форма редактора (совпадает с телом API ноды). */
export type ScenarioNodeForm = ScenarioNode;

export const NODE_TYPE_OPTIONS = [
  { value: "message", label: "Сообщение" },
  { value: "question", label: "Вопрос с кнопками" },
  { value: "question_text", label: "Вопрос (свободный текст)" },
  { value: "show_links", label: "Материалы (ссылки)" },
  { value: "schedule_followups", label: "Напоминания по дням" },
  { value: "offer_booking", label: "Запись на слот" },
  { value: "end", label: "Конец сценария" },
] as const;

export function defaultPayload(type: string): Record<string, unknown> {
  switch (type) {
    case "message":
      return { text: "", next: "" };
    case "question":
      return {
        text: "",
        choices: [
          { id: "a", label: "Вариант A", next: "" },
          { id: "b", label: "Вариант B", next: "" },
        ],
      };
    case "question_text":
      return { text: "", next: "" };
    case "show_links":
      return {
        text: "",
        links: [{ text: "Сайт", url: "https://example.com" }],
        next: "",
      };
    case "schedule_followups":
      return {
        delays_days: [1, 3, 7],
        messages: ["День 1", "День 3", "День 7"],
        next: "",
      };
    case "offer_booking":
      return { text: "Выберите время:", next: "" };
    case "end":
      return { text: "Спасибо!" };
    default:
      return {};
  }
}

export function uniqueNodeKey(existing: string[]): string {
  let n = Date.now();
  let k = `step_${n}`;
  while (existing.includes(k)) {
    n += 1;
    k = `step_${n}`;
  }
  return k;
}
