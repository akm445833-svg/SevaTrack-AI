import { useState } from "react";
import { Cpu, Loader2, Play, Plus, ShieldCheck, XCircle } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import {
  activateModel,
  approveModel,
  listModelRegistry,
  registerCandidate,
  rejectModel,
} from "@/services/mlService";
import { extractErrorMessage } from "@/services/api";
import { Badge } from "@/components/Badge";
import { ErrorState, Spinner } from "@/components/Feedback";
import { formatDateTime } from "@/utils/format";
import type { ModelRegistryEntry } from "@/types/api";

function statusTone(status: string): "green" | "brand" | "amber" | "red" | "slate" {
  if (status === "active") return "green";
  if (status === "approved") return "brand";
  if (status === "candidate") return "amber";
  if (status === "rejected") return "red";
  return "slate";
}

export function ModelRegistryPanel({ onActivated }: { onActivated?: () => void }) {
  const registry = useFetch(() => listModelRegistry(), []);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const runAction = async (key: string, action: () => Promise<string>) => {
    setBusy(key);
    setActionError(null);
    setMessage(null);
    try {
      setMessage(await action());
      registry.refetch();
    } catch (error) {
      setActionError(extractErrorMessage(error));
    } finally {
      setBusy(null);
    }
  };

  const handleRegister = () =>
    runAction("register", async () => {
      const entry = await registerCandidate();
      return `Registered candidate ${entry.version}. Approve it before activation.`;
    });

  const handleApprove = (entry: ModelRegistryEntry) =>
    runAction(`approve-${entry.id}`, async () => {
      await approveModel(entry.id, notes.trim() || undefined);
      return `Approved ${entry.version}. It can now be activated.`;
    });

  const handleReject = (entry: ModelRegistryEntry) =>
    runAction(`reject-${entry.id}`, async () => {
      await rejectModel(entry.id, notes.trim() || undefined);
      return `Rejected ${entry.version}.`;
    });

  const handleActivate = (entry: ModelRegistryEntry) =>
    runAction(`activate-${entry.id}`, async () => {
      await activateModel(entry.id);
      onActivated?.();
      return `Activated ${entry.version}. New predictions use this artifact.`;
    });

  return (
    <section className="card-pad" aria-labelledby="model-registry-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3
            id="model-registry-heading"
            className="flex items-center gap-2 text-base font-semibold text-slate-900"
          >
            <Cpu className="h-4 w-4 text-brand-600" aria-hidden="true" />
            Model lifecycle
          </h3>
          <p className="text-xs text-slate-500">
            Register a trained candidate, approve it, then activate it. Activation is audited and only one
            version serves predictions at a time.
          </p>
        </div>
        <button
          type="button"
          className="btn-secondary"
          onClick={handleRegister}
          disabled={busy !== null}
        >
          {busy === "register" ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Plus className="h-4 w-4" aria-hidden="true" />
          )}
          Register newest candidate
        </button>
      </div>

      <div className="mt-4">
        <label htmlFor="registry-notes" className="text-xs font-medium text-slate-600">
          Decision notes (optional, recorded as the registry note)
        </label>
        <input
          id="registry-notes"
          type="text"
          className="input mt-1 w-full"
          value={notes}
          maxLength={500}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Why is this candidate approved or rejected?"
        />
      </div>

      {message ? (
        <p className="mt-3 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800" role="status">
          {message}
        </p>
      ) : null}
      {actionError ? (
        <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
          {actionError}
        </p>
      ) : null}

      {registry.loading ? (
        <Spinner label="Loading registry…" />
      ) : registry.error ? (
        <ErrorState message={registry.error} onRetry={registry.refetch} title="Registry unavailable" />
      ) : (
        <div className="mt-4 overflow-x-auto">
          {registry.data && registry.data.length > 0 ? (
            <table className="min-w-full divide-y divide-slate-100 text-sm">
              <thead>
                <tr className="table-head">
                  <th className="px-2 py-2">Version</th>
                  <th className="px-2 py-2">Status</th>
                  <th className="px-2 py-2">Dataset</th>
                  <th className="px-2 py-2">Created</th>
                  <th className="px-2 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {registry.data.map((entry) => {
                  const canApprove = entry.status === "candidate";
                  const canActivate = entry.status === "approved" && !entry.is_active;
                  const canReject = entry.status === "candidate" || entry.status === "approved";
                  return (
                    <tr key={entry.id} className="hover:bg-slate-50">
                      <td className="px-2 py-2">
                        <p className="font-medium text-slate-800">{entry.version}</p>
                        {entry.notes ? (
                          <p className="mt-0.5 max-w-xs truncate text-xs text-slate-500">{entry.notes}</p>
                        ) : null}
                      </td>
                      <td className="px-2 py-2">
                        <Badge tone={statusTone(entry.status)}>
                          {entry.is_active ? "active" : entry.status}
                        </Badge>
                        {entry.activated_at ? (
                          <p className="mt-1 text-[11px] text-slate-400">
                            {formatDateTime(entry.activated_at)}
                          </p>
                        ) : null}
                      </td>
                      <td className="px-2 py-2 font-mono text-xs text-slate-600">
                        {entry.dataset_version ?? "—"}
                      </td>
                      <td className="px-2 py-2 text-xs text-slate-500">
                        {formatDateTime(entry.created_at)}
                      </td>
                      <td className="px-2 py-2">
                        <div className="flex flex-wrap justify-end gap-1.5">
                          {canApprove ? (
                            <button
                              type="button"
                              className="btn-secondary btn-xs"
                              onClick={() => handleApprove(entry)}
                              disabled={busy !== null}
                            >
                              {busy === `approve-${entry.id}` ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                              ) : (
                                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                              )}
                              Approve
                            </button>
                          ) : null}
                          {canActivate ? (
                            <button
                              type="button"
                              className="btn-primary btn-xs"
                              onClick={() => handleActivate(entry)}
                              disabled={busy !== null}
                            >
                              {busy === `activate-${entry.id}` ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                              ) : (
                                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                              )}
                              Activate
                            </button>
                          ) : null}
                          {canReject ? (
                            <button
                              type="button"
                              className="btn-ghost btn-xs text-red-600 hover:text-red-700"
                              onClick={() => handleReject(entry)}
                              disabled={busy !== null}
                            >
                              {busy === `reject-${entry.id}` ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                              ) : (
                                <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                              )}
                              Reject
                            </button>
                          ) : null}
                          {entry.is_active ? (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                              Serving
                            </span>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          ) : (
            <p className="py-8 text-center text-sm text-slate-500">
              No registry entries. Train a candidate with <code>python ml/train.py</code>, then register it.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
