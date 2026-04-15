import type { FormEvent } from "react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiFetch, setToken } from "../api/client";

export default function LoginPage() {
  const [token, setT] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const nav = useNavigate();

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setToken(token.trim());
    try {
      await apiFetch("/api/tickets?limit=1");
      nav("/", { replace: true }); // дашборд
    } catch {
      setErr("Токен не принят API. Проверьте VITE_API_BASE и ADMIN_TOKEN.");
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <div className="rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-semibold tracking-tight text-zinc-900">aagramm</h1>
        <p className="mt-1 text-sm text-zinc-500">Админ-панель заявок</p>
        <form className="mt-8 space-y-4" onSubmit={onSubmit}>
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-zinc-500">
              X-Admin-Token
            </label>
            <input
              className="w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2.5 text-sm outline-none ring-stone-500/20 transition focus:border-stone-400 focus:ring-4"
              value={token}
              onChange={(e) => setT(e.target.value)}
              placeholder="Вставьте токен"
              autoComplete="off"
            />
          </div>
          {err && <p className="text-sm text-red-600">{err}</p>}
          <button
            type="submit"
            className="w-full rounded-xl bg-stone-800 px-4 py-2.5 text-sm font-medium text-white shadow transition hover:bg-stone-700"
          >
            Войти
          </button>
        </form>
      </div>
    </div>
  );
}
