import { Link, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth";

export default function Layout() {
  const { user, logout } = useAuth();
  const loc = useLocation();
  const link = (to: string, label: string) => (
    <Link
      to={to}
      className={`px-3 py-2 rounded text-sm font-medium ${
        loc.pathname === to ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-200"
      }`}
    >
      {label}
    </Link>
  );

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-white border-b border-slate-200 px-4 py-2 flex items-center gap-2">
        <span className="font-bold text-slate-900 mr-4">CRS</span>
        {link("/", "Dashboard")}
        {link("/enroll", "Enrol")}
        {user?.role === "admin" && link("/admin", "Admin")}
        <div className="ml-auto flex items-center gap-3 text-sm text-slate-500">
          <span>
            {user?.full_name || user?.email} ({user?.role})
          </span>
          <button onClick={logout} className="text-red-600 hover:underline">
            Log out
          </button>
        </div>
      </header>
      <main className="flex-1 p-4">
        <Outlet />
      </main>
      <footer className="text-center text-xs text-slate-400 py-2 border-t border-slate-200 bg-white">
        Decision-support tool — staff make the final decision. Educational use only; see PRIVACY.md.
      </footer>
    </div>
  );
}
