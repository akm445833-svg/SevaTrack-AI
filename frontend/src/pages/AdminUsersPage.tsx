import { useState, type FormEvent } from "react";
import {
  Lock,
  RefreshCw,
  ScrollText,
  Search,
  ShieldCheck,
  Unlock,
  Users,
} from "lucide-react";
import { Badge } from "@/components/Badge";
import { EmptyState, ErrorState, InlineNotice, Spinner } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { useAuth } from "@/context/AuthContext";
import { useFetch } from "@/hooks/useFetch";
import {
  getAuditActions,
  listAuditLogs,
  listUsers,
  updateUser,
  type UserUpdatePayload,
} from "@/services/adminService";
import { extractErrorMessage } from "@/services/api";
import type { User } from "@/types/api";
import { formatDateTime } from "@/utils/format";

type Tab = "users" | "audit";
type Notice = { tone: "success" | "warning" | "info"; message: string };

const PAGE_SIZE = 20;

function userStatus(user: User): { label: string; tone: "green" | "amber" | "red" } {
  if (user.is_disabled) return { label: "Disabled", tone: "red" };
  if (user.is_locked) return { label: "Locked", tone: "amber" };
  return { label: "Active", tone: "green" };
}

export function AdminUsersPage() {
  const { user: currentUser } = useAuth();
  const [tab, setTab] = useState<Tab>("users");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [role, setRole] = useState<"" | "citizen" | "admin">("");
  const [status, setStatus] = useState<"" | "locked" | "active">("");
  const [page, setPage] = useState(1);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const [actionFilter, setActionFilter] = useState("");
  const [auditPage, setAuditPage] = useState(1);

  const usersState = useFetch(
    () =>
      listUsers({
        search: search || undefined,
        role: role || undefined,
        locked: status === "" ? undefined : status === "locked",
        page,
        page_size: PAGE_SIZE,
      }),
    [search, role, status, page],
  );

  const auditActions = useFetch(getAuditActions);

  const auditState = useFetch(
    () =>
      listAuditLogs({
        action: actionFilter || undefined,
        page: auditPage,
        page_size: PAGE_SIZE,
      }),
    [actionFilter, auditPage],
    { enabled: tab === "audit" },
  );

  const handleSearch = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSearch(searchInput.trim());
    setPage(1);
  };

  const handleUpdate = async (target: User, payload: UserUpdatePayload) => {
    setBusyId(target.id);
    setNotice(null);
    try {
      const updated = await updateUser(target.id, payload);
      const changes: string[] = [];
      if (payload.role) changes.push(`role set to ${updated.role}`);
      if (payload.is_locked !== undefined) {
        changes.push(updated.is_disabled ? "account disabled" : "account enabled");
      }
      setNotice({
        tone: "success",
        message: `${updated.email}: ${changes.join(", ") || "updated"}`,
      });
      usersState.refetch();
    } catch (error) {
      setNotice({ tone: "warning", message: extractErrorMessage(error) });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Users & access</h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-600">
            Manage citizen and administrator accounts, lock compromised accounts and review the
            append-only security audit trail. Role and lock changes take effect immediately and
            invalidate existing sessions.
          </p>
        </div>
        <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1">
          <button
            type="button"
            className={tab === "users" ? "btn bg-brand-700 px-3 py-1.5 text-white" : "btn-ghost px-3 py-1.5"}
            onClick={() => setTab("users")}
          >
            <Users className="h-4 w-4" aria-hidden="true" />
            Users
          </button>
          <button
            type="button"
            className={tab === "audit" ? "btn bg-brand-700 px-3 py-1.5 text-white" : "btn-ghost px-3 py-1.5"}
            onClick={() => setTab("audit")}
          >
            <ScrollText className="h-4 w-4" aria-hidden="true" />
            Audit log
          </button>
        </div>
      </header>

      {notice ? <InlineNotice tone={notice.tone}>{notice.message}</InlineNotice> : null}

      {tab === "users" ? (
        <section className="card-pad space-y-5">
          <form className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto]" onSubmit={handleSearch}>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <input
                className="input pl-9"
                placeholder="Search by name or email"
                aria-label="Search users"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
            </div>
            <select
              className="input"
              aria-label="Filter by role"
              value={role}
              onChange={(event) => {
                setRole(event.target.value as "" | "citizen" | "admin");
                setPage(1);
              }}
            >
              <option value="">All roles</option>
              <option value="citizen">Citizens</option>
              <option value="admin">Administrators</option>
            </select>
            <select
              className="input"
              aria-label="Filter by status"
              value={status}
              onChange={(event) => {
                setStatus(event.target.value as "" | "locked" | "active");
                setPage(1);
              }}
            >
              <option value="">Any status</option>
              <option value="active">Active</option>
              <option value="locked">Locked or disabled</option>
            </select>
          </form>

          {usersState.loading ? <Spinner label="Loading accounts…" /> : null}
          {usersState.error ? (
            <ErrorState message={usersState.error} onRetry={usersState.refetch} />
          ) : null}

          {!usersState.loading && !usersState.error && usersState.data ? (
            usersState.data.items.length === 0 ? (
              <EmptyState title="No matching accounts" description="Adjust the search filters." />
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead>
                      <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                        <th className="pb-2 pr-4 font-semibold">Account</th>
                        <th className="pb-2 pr-4 font-semibold">Role</th>
                        <th className="pb-2 pr-4 font-semibold">Status</th>
                        <th className="pb-2 pr-4 font-semibold">Last sign-in</th>
                        <th className="pb-2 font-semibold">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {usersState.data.items.map((item) => {
                        const isSelf = currentUser?.id === item.id;
                        const statusInfo = userStatus(item);
                        return (
                          <tr key={item.id}>
                            <td className="py-3 pr-4">
                              <p className="font-semibold text-slate-900">
                                {item.name}
                                {isSelf ? (
                                  <span className="ml-2 text-xs font-normal text-slate-400">(you)</span>
                                ) : null}
                              </p>
                              <p className="text-xs text-slate-500">{item.email}</p>
                              <p className="text-xs text-slate-400">
                                Joined {formatDateTime(item.created_at)}
                              </p>
                            </td>
                            <td className="py-3 pr-4">
                              <select
                                className="input py-1.5"
                                aria-label={`Role for ${item.email}`}
                                value={item.role}
                                disabled={isSelf || busyId === item.id}
                                onChange={(event) =>
                                  handleUpdate(item, {
                                    role: event.target.value as "citizen" | "admin",
                                  })
                                }
                              >
                                <option value="citizen">Citizen</option>
                                <option value="admin">Administrator</option>
                              </select>
                            </td>
                            <td className="py-3 pr-4">
                              <div className="flex flex-wrap gap-1.5">
                                <Badge tone={statusInfo.tone}>{statusInfo.label}</Badge>
                                {item.email_verified === false ? (
                                  <Badge tone="slate">Unverified email</Badge>
                                ) : null}
                              </div>
                              {(item.failed_login_attempts ?? 0) > 0 ? (
                                <p className="mt-1 text-xs text-slate-500">
                                  {item.failed_login_attempts} failed attempts
                                </p>
                              ) : null}
                            </td>
                            <td className="py-3 pr-4 text-slate-600">
                              {formatDateTime(item.last_login_at)}
                            </td>
                            <td className="py-3">
                              {isSelf ? (
                                <span className="text-xs text-slate-400">Self-managed</span>
                              ) : (
                                <button
                                  type="button"
                                  className="btn-secondary px-2.5 py-1.5 text-xs"
                                  disabled={busyId === item.id}
                                  onClick={() =>
                                    handleUpdate(item, { is_locked: !item.is_disabled })
                                  }
                                  aria-label={
                                    item.is_disabled
                                      ? `Enable account ${item.email}`
                                      : `Disable account ${item.email}`
                                  }
                                >
                                  {item.is_disabled ? (
                                    <>
                                      <Unlock className="h-3.5 w-3.5" aria-hidden="true" />
                                      Enable
                                    </>
                                  ) : (
                                    <>
                                      <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                                      Disable
                                    </>
                                  )}
                                </button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <Pagination
                  page={usersState.data.page}
                  pages={usersState.data.pages}
                  total={usersState.data.total}
                  onPageChange={setPage}
                />
              </>
            )
          ) : null}

          <p className="flex items-start gap-2 text-xs text-slate-500">
            <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            Administrators cannot change their own role or disable their own account, so the console
            cannot lock itself out.
          </p>
        </section>
      ) : (
        <section className="card-pad space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Security audit trail</h2>
              <p className="text-sm text-slate-600">
                Authentication, account and storage events recorded on the server.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <select
                className="input py-1.5"
                aria-label="Filter audit events by action"
                value={actionFilter}
                onChange={(event) => {
                  setActionFilter(event.target.value);
                  setAuditPage(1);
                }}
              >
                <option value="">All actions</option>
                {(auditActions.data ?? []).map((action) => (
                  <option key={action} value={action}>
                    {action.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn-secondary px-2.5 py-2"
                onClick={() => auditState.refetch()}
                aria-label="Refresh audit log"
              >
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          {auditState.loading ? <Spinner label="Loading audit events…" /> : null}
          {auditState.error ? (
            <ErrorState message={auditState.error} onRetry={auditState.refetch} />
          ) : null}

          {!auditState.loading && !auditState.error && auditState.data ? (
            auditState.data.items.length === 0 ? (
              <EmptyState title="No audit events" description="Events appear as accounts are used." />
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead>
                      <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                        <th className="pb-2 pr-4 font-semibold">When</th>
                        <th className="pb-2 pr-4 font-semibold">Action</th>
                        <th className="pb-2 pr-4 font-semibold">Actor</th>
                        <th className="pb-2 pr-4 font-semibold">Detail</th>
                        <th className="pb-2 font-semibold">IP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {auditState.data.items.map((entry) => (
                        <tr key={entry.id}>
                          <td className="whitespace-nowrap py-3 pr-4 text-slate-600">
                            {formatDateTime(entry.created_at)}
                          </td>
                          <td className="py-3 pr-4">
                            <Badge tone="brand">{entry.action.replaceAll("_", " ")}</Badge>
                          </td>
                          <td className="py-3 pr-4">
                            <p className="text-slate-900">{entry.actor_email ?? "—"}</p>
                            <p className="text-xs text-slate-500">{entry.actor_role ?? ""}</p>
                          </td>
                          <td className="max-w-sm py-3 pr-4 text-slate-600">
                            {entry.detail ?? "—"}
                            {entry.target_type ? (
                              <span className="block text-xs text-slate-400">
                                {entry.target_type} {entry.target_id ?? ""}
                              </span>
                            ) : null}
                          </td>
                          <td className="py-3 font-mono text-xs text-slate-500">
                            {entry.ip_address ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pagination
                  page={auditState.data.page}
                  pages={auditState.data.pages}
                  total={auditState.data.total}
                  onPageChange={setAuditPage}
                />
              </>
            )
          ) : null}
        </section>
      )}
    </div>
  );
}
