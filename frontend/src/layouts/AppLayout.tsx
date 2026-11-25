import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BadgeCheck,
  Bell,
  Bot,
  Bus,
  ClipboardList,
  Database,
  HeartPulse,
  LayoutDashboard,
  LogOut,
  Map,
  MapPin,
  Menu,
  MessageSquare,
  Search,
  ShieldCheck,
  Upload,
  UsersRound,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { NotificationsMenu } from "@/components/NotificationsMenu";
import { ProvenanceBadge } from "@/components/Provenance";

const NAV_ITEMS = [
  { label: "Citizen Dashboard", to: "/dashboard", icon: LayoutDashboard },
  { label: "Unified Search", to: "/search", icon: Search },
  { label: "Smart Assistant", to: "/assistant", icon: Bot },
  { label: "Facility Explorer", to: "/facilities", icon: Search },
  { label: "Healthcare", to: "/healthcare", icon: HeartPulse },
  { label: "Transport", to: "/transport", icon: Bus },
  { label: "India Map", to: "/map", icon: Map },
  { label: "Coverage", to: "/coverage", icon: MapPin },
  { label: "AI Analytics", to: "/analytics", icon: BarChart3 },
  { label: "My Reports", to: "/complaints", icon: ClipboardList },
  { label: "Notifications", to: "/notifications", icon: Bell },
];

const ADMIN_ITEMS = [
  { label: "Admin Console", to: "/admin", icon: ShieldCheck },
  { label: "Complaint Desk", to: "/admin/complaints", icon: MessageSquare },
  { label: "Verification Queue", to: "/admin/verify", icon: BadgeCheck },
  { label: "Users & Audit", to: "/admin/users", icon: UsersRound },
  { label: "Bulk Import", to: "/admin/import", icon: Upload },
  { label: "Data Sources", to: "/admin/sources", icon: Database },
  { label: "Healthcare Admin", to: "/admin/healthcare", icon: HeartPulse },
  { label: "Transport Admin", to: "/admin/transport", icon: Bus },
];

function sideClass({ isActive }: { isActive: boolean }) {
  return `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
    isActive ? "bg-brand-700 text-white shadow-sm" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;
}

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "Citizen Dashboard",
  "/search": "Unified Search",
  "/assistant": "Smart Citizen Assistant",
  "/facilities": "Facility Explorer",
  "/healthcare": "Healthcare Directory",
  "/transport": "Transport Schedules",
  "/analytics": "AI Analytics",
  "/map": "India Facility Map",
  "/coverage": "Data Coverage",
  "/complaints": "My Reports",
  "/complaints/new": "Report an Issue",
  "/notifications": "Notification Center",
  "/admin": "Administrator Console",
  "/admin/complaints": "Citizen Complaint Desk",
  "/admin/verify": "Facility Verification Queue",
  "/admin/users": "Users & Access Control",
  "/admin/import": "Bulk Data Import",
  "/admin/sources": "Data Sources & Provenance",
  "/admin/healthcare": "Healthcare Administration",
  "/admin/transport": "Transport Administration",
};

export function AppLayout() {
  const { user, isAdmin, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState("");

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  const title =
    PAGE_TITLES[location.pathname] ??
    (location.pathname.startsWith("/facilities/")
      ? "Facility Details"
      : location.pathname.startsWith("/complaints/")
        ? "Complaint Details"
        : "SevaTrack AI");

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const sidebar = (
    <div className="flex h-full flex-col gap-6 p-4">
      <Link to="/dashboard" className="flex items-center gap-2.5 px-1">
        <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-brand-600 to-brand-800 text-white shadow-sm">
          <Activity className="h-5 w-5" aria-hidden="true" />
        </span>
        <span className="leading-tight">
          <span className="block text-base font-bold tracking-tight text-slate-900">SevaTrack AI</span>
          <span className="block text-[10px] font-medium uppercase tracking-widest text-brand-600">
            Intelligence console
          </span>
        </span>
      </Link>

      <nav className="flex flex-1 flex-col gap-1" aria-label="Dashboard navigation">
        <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Monitor</p>
        {NAV_ITEMS.map((item) => (
          <NavLink key={item.to} to={item.to} className={sideClass} end={item.to === "/dashboard"}>
            <item.icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            {item.label}
          </NavLink>
        ))}
        {isAdmin ? (
          <>
            <p className="px-3 pb-1 pt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Administration
            </p>
            {ADMIN_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} className={sideClass} end={item.to === "/admin"}>
                <item.icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {item.label}
              </NavLink>
            ))}
          </>
        ) : null}
      </nav>

      <div className="space-y-3 border-t border-slate-200 pt-4">
        <ProvenanceBadge />
        <div className="flex items-center gap-2.5 rounded-xl bg-slate-50 p-2.5">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-100 text-sm font-bold text-brand-800">
            {user?.name?.slice(0, 1).toUpperCase() ?? "U"}
          </span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">{user?.name}</p>
            <p className="truncate text-xs text-slate-500">{isAdmin ? "Administrator" : "Citizen"}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          Sign out
        </button>
        <Link
          to="/"
          className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-900"
        >
          <Database className="h-4 w-4" aria-hidden="true" />
          Public site
        </Link>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        {sidebar}
      </aside>

      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-slate-900/40"
            onClick={() => setOpen(false)}
            aria-hidden="true"
          />
          <aside className="absolute inset-y-0 left-0 w-72 bg-white shadow-float">
            <div className="flex justify-end p-2">
              <button type="button" className="btn-ghost" onClick={() => setOpen(false)} aria-label="Close menu">
                <X className="h-5 w-5" />
              </button>
            </div>
            {sidebar}
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="btn-ghost -ml-2 lg:hidden"
              onClick={() => setOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-lg font-bold tracking-tight text-slate-900">{title}</h1>
              <p className="hidden text-xs text-slate-500 sm:block">
                Predictions update from the latest operational history in the database
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <form
              className="hidden lg:block"
              onSubmit={(event) => {
                event.preventDefault();
                const term = quickSearch.trim();
                if (term.length >= 2) {
                  navigate(`/search?q=${encodeURIComponent(term)}`);
                  setQuickSearch("");
                }
              }}
            >
              <label htmlFor="layout-quick-search" className="sr-only">
                Search facilities, doctors and transport
              </label>
              <input
                id="layout-quick-search"
                type="search"
                className="input w-56 py-1.5 text-sm"
                placeholder="Search services…"
                value={quickSearch}
                onChange={(event) => setQuickSearch(event.target.value)}
              />
            </form>
            <NotificationsMenu />
            {isAdmin ? (
              <Link to="/admin" className="btn-secondary hidden sm:inline-flex">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Admin
              </Link>
            ) : null}
            <span className="hidden rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-200 sm:inline-flex">
              API connected
            </span>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto w-full max-w-7xl">
            <Outlet />
          </div>
        </main>

        <footer className="border-t border-slate-200 px-4 py-4 text-center text-xs text-slate-400 sm:px-6">
          SevaTrack AI · Facility records are labelled by data origin and verification status. Predictions
          are model estimates, not verified live facility status.
        </footer>
      </div>
    </div>
  );
}
