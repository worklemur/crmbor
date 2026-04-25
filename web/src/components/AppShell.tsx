import type { ReactNode } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { clearToken } from "../api/client";

const navCls = ({ isActive }: { isActive: boolean }) =>
  `rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive ? "bg-stone-800 text-white" : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
  }`;

export default function AppShell({ children }: { children?: ReactNode }) {
  const navigate = useNavigate();
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 border-r border-zinc-200 bg-white p-4">
        <div className="mb-8 font-semibold tracking-tight text-zinc-900">aagramm</div>
        <nav className="flex flex-col gap-1">
          <NavLink to="/" end className={navCls}>
            Обзор
          </NavLink>
          <NavLink to="/tickets" className={navCls}>
            Заявки
          </NavLink>
          <NavLink to="/users" className={navCls}>
            Пользователи
          </NavLink>
          <NavLink to="/activity" className={navCls}>
            События БД
          </NavLink>
          <NavLink to="/bot-log" className={navCls}>
            Лог бота
          </NavLink>
          <NavLink to="/channels" className={navCls}>
            Каналы
          </NavLink>
          <NavLink to="/calendar" className={navCls}>
            Календарь
          </NavLink>
          <NavLink to="/bookings" className={navCls}>
            Записи на слоты
          </NavLink>
          <NavLink to="/funnel" className={navCls}>
            Воронка
          </NavLink>
        </nav>
        <button
          type="button"
          className="mt-8 w-full rounded-lg border border-zinc-200 px-3 py-2 text-sm text-zinc-600 hover:bg-zinc-50"
          onClick={() => {
            clearToken();
            navigate("/login", { replace: true });
          }}
        >
          Выйти
        </button>
      </aside>
      <main className="min-w-0 flex-1 bg-zinc-50">{children ?? <Outlet />}</main>
    </div>
  );
}
