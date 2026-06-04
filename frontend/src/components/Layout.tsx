import { useEffect, useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth";

export default function Layout() {
  const { user, logout } = useAuth();
  const loc = useLocation();
  const [open, setOpen] = useState(false);

  // Close the mobile menu whenever the route changes.
  useEffect(() => {
    setOpen(false);
  }, [loc.pathname]);

  const navClass = (to: string) =>
    `px-3 py-2 rounded text-sm font-medium ${
      loc.pathname === to ? "bg-gold text-navy" : "text-slate-300 hover:bg-navy-700 hover:text-white"
    }`;

  const links = (
    <>
      <Link to="/" className={navClass("/")}>
        Dashboard
      </Link>
      <Link to="/customers" className={navClass("/customers")}>
        Customers
      </Link>
      <Link to="/enroll" className={navClass("/enroll")}>
        Enrol
      </Link>
      {user?.role === "admin" && (
        <Link to="/admin" className={navClass("/admin")}>
          Admin
        </Link>
      )}
    </>
  );

  return (
    <div className="min-h-screen flex flex-col overflow-x-hidden">
      <header className="bg-navy px-4 py-2">
        <div className="flex items-center gap-3">
          <Link to="/" className="font-display text-2xl font-bold tracking-widest text-gold">
            CRS
          </Link>

          {/* Desktop nav */}
          <nav className="hidden md:flex items-center gap-2">{links}</nav>

          <div className="ml-auto hidden md:flex items-center gap-3 text-sm text-slate-400">
            <span>
              {user?.full_name || user?.email} ({user?.role})
            </span>
            <button onClick={logout} className="text-gold hover:underline">
              Log out
            </button>
          </div>

          {/* Mobile hamburger */}
          <button
            onClick={() => setOpen((o) => !o)}
            className="ml-auto md:hidden text-slate-100 p-2"
            aria-label="Toggle menu"
          >
            <svg
              width="26"
              height="26"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              {open ? (
                <path d="M6 6l12 12M6 18L18 6" />
              ) : (
                <path d="M4 6h16M4 12h16M4 18h16" />
              )}
            </svg>
          </button>
        </div>

        {/* Mobile menu */}
        {open && (
          <nav className="md:hidden mt-2 flex flex-col gap-1 border-t border-navy-700 pt-2">
            {links}
            <div className="flex items-center justify-between mt-2 pt-2 border-t border-navy-700 text-sm text-slate-400">
              <span className="truncate">
                {user?.full_name || user?.email} ({user?.role})
              </span>
              <button onClick={logout} className="text-gold hover:underline flex-shrink-0 ml-2">
                Log out
              </button>
            </div>
          </nav>
        )}
      </header>

      <main className="flex-1 p-4">
        <Outlet />
      </main>

      <footer className="text-center text-xs text-slate-400 py-2 border-t border-slate-200 bg-white">
        Decision-support tool - staff make the final decision. Educational use only; see PRIVACY.md.
      </footer>
    </div>
  );
}
