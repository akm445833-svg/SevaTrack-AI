import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { Activity, LogOut, Menu, Search, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { ProvenanceBadge } from "@/components/Provenance";

const PUBLIC_NAV = [
  { label: "Overview", to: "/" },
  { label: "AI Assistant", to: "/assistant" },
  { label: "Facility Explorer", to: "/facilities" },
  { label: "Healthcare", to: "/healthcare" },
  { label: "Transport", to: "/transport" },
  { label: "India Map", to: "/map" },
  { label: "Coverage", to: "/coverage" },
  { label: "AI Analytics", to: "/analytics" },
];

function navClass({ isActive }: { isActive: boolean }) {
  return `rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive ? "bg-brand-50 text-brand-800" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;
}

export function PublicLayout() {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState("");

  const handleLogout = () => {
    logout();
    setOpen(false);
    navigate("/");
  };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/85 backdrop-blur">
        <div className="container-page flex h-16 items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2.5" onClick={() => setOpen(false)}>
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-brand-600 to-brand-800 text-white shadow-sm">
              <Activity className="h-5 w-5" aria-hidden="true" />
            </span>
            <span className="leading-tight">
              <span className="block text-base font-bold tracking-tight text-slate-900">SevaTrack AI</span>
              <span className="block text-[10px] font-medium uppercase tracking-widest text-brand-600">
                Facility reliability intelligence
              </span>
            </span>
          </Link>

          <nav className="hidden items-center gap-1 xl:flex" aria-label="Main navigation">
            {PUBLIC_NAV.map((item) => (
              <NavLink key={item.to} to={item.to} className={navClass} end={item.to === "/"}>
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-2 xl:flex">
            <form
              className="hidden 2xl:block"
              onSubmit={(event) => {
                event.preventDefault();
                const term = quickSearch.trim();
                if (term.length >= 2) {
                  navigate(`/search?q=${encodeURIComponent(term)}`);
                  setQuickSearch("");
                  setOpen(false);
                }
              }}
            >
              <label htmlFor="public-quick-search" className="sr-only">
                Search facilities, doctors and transport
              </label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="public-quick-search"
                  type="search"
                  className="input w-56 py-1.5 pl-9 text-sm"
                  placeholder="Search services…"
                  value={quickSearch}
                  onChange={(event) => setQuickSearch(event.target.value)}
                />
              </div>
            </form>
            {user ? (
              <>
                <Link to="/dashboard" className="btn-secondary">
                  Dashboard
                </Link>
                {isAdmin ? (
                  <Link to="/admin" className="btn-secondary">
                    Admin
                  </Link>
                ) : null}
                <button type="button" className="btn-ghost" onClick={handleLogout}>
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  Sign out
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn-ghost">
                  Sign in
                </Link>
                <Link to="/register" className="btn-primary">
                  Get started
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            className="btn-ghost xl:hidden"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-label="Toggle navigation menu"
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {open ? (
          <div className="border-t border-slate-200 bg-white px-4 py-4 xl:hidden">
            <nav className="flex flex-col gap-1" aria-label="Mobile navigation">
              {PUBLIC_NAV.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={navClass}
                  end={item.to === "/"}
                  onClick={() => setOpen(false)}
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
            <div className="mt-4 flex flex-col gap-2 border-t border-slate-100 pt-4">
              {user ? (
                <>
                  <Link to="/dashboard" className="btn-secondary" onClick={() => setOpen(false)}>
                    Dashboard
                  </Link>
                  {isAdmin ? (
                    <Link to="/admin" className="btn-secondary" onClick={() => setOpen(false)}>
                      Admin console
                    </Link>
                  ) : null}
                  <button type="button" className="btn-ghost" onClick={handleLogout}>
                    Sign out
                  </button>
                </>
              ) : (
                <>
                  <Link to="/login" className="btn-secondary" onClick={() => setOpen(false)}>
                    Sign in
                  </Link>
                  <Link to="/register" className="btn-primary" onClick={() => setOpen(false)}>
                    Create account
                  </Link>
                </>
              )}
            </div>
          </div>
        ) : null}
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="container-page grid gap-8 py-10 md:grid-cols-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-700 text-white">
                <Activity className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="font-bold text-slate-900">SevaTrack AI</span>
            </div>
            <p className="mt-3 max-w-sm text-sm text-slate-600">
              Track services. Predict availability. Improve reliability. AI-based public facility availability
              and reliability intelligence for India.
            </p>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Explore</h3>
            <ul className="mt-3 space-y-2 text-sm text-slate-600">
              {PUBLIC_NAV.map((item) => (
                <li key={item.to}>
                  <Link to={item.to} className="hover:text-brand-700">
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Data transparency</h3>
            <div className="mt-3 space-y-3 text-sm text-slate-600">
              <ProvenanceBadge />
              <p>
                Every facility carries a data-origin label and a verification status. Synthetic demonstration
                records, imported records, administrator entries and citizen reports are kept distinct, and
                only facilities reviewed by an administrator appear as verified.
              </p>
              <p className="text-xs text-slate-400">
                Predictions are model estimates, not live operational status. Always verify with the facility
                operator.
              </p>
            </div>
          </div>
        </div>
        <div className="border-t border-slate-100 py-4 text-center text-xs text-slate-400">
          SevaTrack AI · B.Tech AIML demonstration project · {new Date().getFullYear()}
        </div>
      </footer>
    </div>
  );
}
