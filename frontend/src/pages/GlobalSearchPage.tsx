import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronRight, Search } from "lucide-react";
import { useFetch } from "@/hooks/useFetch";
import { useDebounce } from "@/hooks/useDebounce";
import { globalSearch } from "@/services/searchService";
import { Badge } from "@/components/Badge";
import { EmptyState, InlineNotice, Spinner } from "@/components/Feedback";
import { OriginBadge } from "@/components/Provenance";

export function GlobalSearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = searchParams.get("q") ?? "";
  const [input, setInput] = useState(query);
  const debounced = useDebounce(input, 300);
  const results = useFetch(() => globalSearch(debounced, 8), [debounced], {
    enabled: debounced.trim().length >= 2,
  });

  const submit = () => {
    const params = new URLSearchParams(searchParams);
    if (input.trim()) params.set("q", input.trim());
    else params.delete("q");
    setSearchParams(params, { replace: true });
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm text-slate-500">
          One search across facilities, hospitals, doctors and transport schedules.
        </p>
        <h2 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900">
          <Search className="h-6 w-6 text-brand-700" aria-hidden="true" />
          Unified search
        </h2>
      </div>

      <form
        className="card-pad flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <div className="min-w-[240px] flex-1">
          <label htmlFor="global-search" className="label">
            Search services
          </label>
          <input
            id="global-search"
            type="search"
            className="input"
            placeholder="Hospital, doctor, bus route, train, stop…"
            value={input}
            onChange={(event) => setInput(event.target.value)}
          />
        </div>
        <button type="submit" className="btn-primary">
          <Search className="h-4 w-4" aria-hidden="true" />
          Search
        </button>
      </form>

      <InlineNotice tone="info">
        Result groups keep the original source label. A facility marked synthetic demo or unverified
        stays that way, wherever it appears.
      </InlineNotice>

      {debounced.trim().length < 2 ? (
        <div className="card-pad">
          <EmptyState
            title="Type at least two characters"
            description="Search by facility name, doctor name, hospital, route number, stop or station."
          />
        </div>
      ) : results.loading ? (
        <Spinner label="Searching…" />
      ) : results.error ? (
        <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{results.error}</p>
      ) : !results.data || results.data.total === 0 ? (
        <div className="card-pad">
          <EmptyState
            title={`No matches for “${results.data?.query ?? debounced}”`}
            description="No stored record matches this search. SevaTrack does not invent results to fill the page."
          />
        </div>
      ) : (
        <div className="space-y-6">
          <p className="text-sm text-slate-500">
            {results.data.total} results across {results.data.groups.length} groups
          </p>
          {results.data.groups.map((group) => (
            <section key={group.kind} className="card overflow-hidden">
              <header className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
                <h3 className="text-sm font-semibold text-slate-900">{group.label}</h3>
                <Badge tone="slate">{group.items.length}</Badge>
              </header>
              <ul className="divide-y divide-slate-100">
                {group.items.map((item) => (
                  <li key={`${item.kind}-${item.id}`}>
                    <Link
                      to={item.href}
                      className="flex items-center justify-between gap-3 px-5 py-3 transition hover:bg-slate-50"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-900">{item.title}</p>
                        <p className="truncate text-xs text-slate-500">
                          {item.subtitle ?? "No further detail"}
                          {item.city || item.state
                            ? ` · ${[item.city, item.state].filter(Boolean).join(", ")}`
                            : ""}
                        </p>
                        <p className="mt-0.5 text-[11px] text-slate-400">
                          Matched on {item.match_reason.toLowerCase()}
                        </p>
                      </div>
                      <div className="flex shrink-0 flex-wrap items-center justify-end gap-1.5">
                        {item.data_origin ? <OriginBadge origin={item.data_origin} /> : null}
                        {item.verification_status === "verified" ? (
                          <Badge tone="green">Verified</Badge>
                        ) : item.verification_status === "unverified" ? (
                          <Badge tone="amber">Unverified</Badge>
                        ) : item.verification_status === "rejected" ? (
                          <Badge tone="red">Rejected</Badge>
                        ) : null}
                        <ChevronRight className="h-4 w-4 text-slate-400" aria-hidden="true" />
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
