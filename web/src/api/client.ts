const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

const TOKEN_KEY = "aagramm_admin_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

function formatApiError(status: number, text: string): string {
  if (!text) return statusText(status);
  try {
    const j = JSON.parse(text) as { detail?: unknown };
    const d = j.detail;
    if (typeof d === "string") return d;
    if (d && typeof d === "object" && "message" in d && typeof (d as { message: string }).message === "string") {
      return (d as { message: string }).message;
    }
    return text;
  } catch {
    return text;
  }
}

function statusText(status: number): string {
  if (status === 409) return "Конфликт версии — обновите страницу.";
  if (status === 422) return "Ошибка валидации.";
  return `HTTP ${status}`;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  if (token) {
    headers.set("X-Admin-Token", token);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (res.status === 401) {
    clearToken();
    throw new Error("unauthorized");
  }
  const text = await res.text();
  if (!res.ok) {
    throw new Error(formatApiError(res.status, text));
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return (text ? (JSON.parse(text) as T) : (undefined as T));
}

export type Ticket = {
  id: number;
  user_id: number;
  title: string;
  body: string;
  status: string;
  assignee_telegram_id: number | null;
  version: number;
  created_at: string;
  updated_at: string;
  requester_telegram_id: number;
  requester_username: string | null;
};

export type AdminUser = {
  id: number;
  telegram_id: number;
  username: string | null;
  open_tickets_count: number;
};

export type AdminUserListResponse = {
  items: AdminUser[];
  total: number;
  skip: number;
  limit: number;
};

export type AdminUserDetailResponse = {
  user: AdminUser;
  tickets: Ticket[];
};

export type TimelineItem = {
  type: string;
  at?: string | null;
  old_status?: string | null;
  new_status?: string | null;
  body?: string;
  internal?: boolean;
  author_type?: string;
  id?: number;
  action?: string;
  meta?: Record<string, unknown>;
  direction?: string | null;
  delivery_status?: string | null;
  delivery_error?: string | null;
  telegram_message_id?: number | null;
};

export type TimelineResponse = {
  ticket_id: number;
  items: TimelineItem[];
};

export type AdminDashboard = {
  users_count: number;
  tickets_total: number;
  tickets_by_status: Record<string, number>;
  tickets_by_status_view?: Record<string, number>;
  last_24h: {
    admin_events: number;
    raw_messages: number;
    bot_events: number;
  };
};

export type MongoEventDoc = Record<string, unknown> & { _id: string };

export type AdminEventFiltersMeta = {
  admin_event_types: string[];
  admin_event_ops: string[];
  bot_actions: string[];
};
