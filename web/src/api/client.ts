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
  first_start_payload?: string | null;
  first_channel_id?: number | null;
};

export type TrafficChannel = {
  id: number;
  code: string;
  name: string;
  description: string | null;
  is_active: boolean;
  created_at: string;
};

export type MeetingSlot = {
  id: number;
  starts_at: string;
  ends_at: string;
  capacity: number;
  staff_user_id: number | null;
  status: string;
  booked: number;
};

export type SlotBulkResult = {
  created: number;
  skipped: number;
  slot_ids: number[];
};

export type BookingAdminRow = {
  id: number;
  slot_id: number;
  user_id: number;
  telegram_id: number;
  username: string | null;
  lead_session_id: number | null;
  status: string;
  created_at: string | null;
  slot_starts_at: string | null;
  slot_ends_at: string | null;
  slot_status: string | null;
};

export type BookingsListResponse = {
  items: BookingAdminRow[];
  total: number;
  skip: number;
  limit: number;
};

export type ScenarioNode = {
  node_key: string;
  type: string;
  payload: Record<string, unknown>;
  sort_order: number;
};

export type ScenarioDetail = {
  id: number;
  name: string;
  is_default?: boolean;
  is_active?: boolean;
  nodes: ScenarioNode[];
};

export type AdminUserListResponse = {
  items: AdminUser[];
  total: number;
  skip: number;
  limit: number;
};

export type FunnelSessionSnapshot = {
  id: number;
  scenario_id: number;
  scenario_name: string | null;
  current_node_key: string;
  context: Record<string, unknown>;
  channel_id: number | null;
  channel_code: string | null;
  channel_name: string | null;
  created_at: string | null;
  updated_at: string | null;
  completed_at: string | null;
};

export type UserFunnelSnapshot = {
  first_channel: { id: number; code: string; name: string } | null;
  active_session: FunnelSessionSnapshot | null;
  recent_sessions: FunnelSessionSnapshot[];
};

export type AdminUserDetailResponse = {
  user: AdminUser;
  tickets: Ticket[];
  funnel?: UserFunnelSnapshot;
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
  funnel?: {
    active_lead_sessions: number;
    by_current_node: Record<string, number>;
    active_by_channel: { id: number; code: string; name: string; active_leads: number }[];
  };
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
