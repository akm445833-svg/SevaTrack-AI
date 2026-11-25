import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Bot,
  BrainCircuit,
  Building2,
  Bus,
  ClipboardList,
  ExternalLink,
  LocateFixed,
  MapPin,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  TrainFront,
  Trash2,
  X,
  type LucideIcon,
} from "lucide-react";
import { EmptyState, InlineNotice } from "@/components/Feedback";
import { OriginBadge, VerificationBadge } from "@/components/Provenance";
import { extractErrorMessage } from "@/services/api";
import { queryAssistant } from "@/services/assistantService";
import { searchPlaces } from "@/services/geoService";
import { safeExternalUrl } from "@/utils/url";
import type {
  AssistantCard,
  AssistantCardType,
  AssistantLanguage,
  AssistantLocation,
  AssistantResponse,
  AssistantState,
  PlaceSearchResult,
} from "@/types/api";

const HISTORY_KEY = "sevatrack.assistant.history.v1";
const MAX_HISTORY_TURNS = 30;

const DEFAULT_SUGGESTIONS = {
  en: [
    "Show hospitals near me",
    "Find a cardiologist",
    "Show doctors and their OPD timings",
    "Show bus routes",
    "Find railway stations near me",
    "Check the status of my complaint",
  ],
  hi: [
    "मेरे पास के अस्पताल दिखाओ",
    "हृदय रोग विशेषज्ञ खोजो",
    "डॉक्टरों का OPD समय बताओ",
    "बस रूट दिखाओ",
    "मेरे पास के रेलवे स्टेशन खोजो",
    "मेरी शिकायत की स्थिति बताओ",
  ],
};

const STATE_LABELS: Record<AssistantState, string> = {
  answered: "Grounded answer",
  needs_location: "Location needed",
  needs_auth: "Sign-in needed",
  needs_reference: "Reference needed",
  needs_entity: "Choose a record",
  no_results: "No matching SevaTrack records",
  unsupported: "Outside supported data",
};

const CARD_ICONS: Record<AssistantCardType, LucideIcon> = {
  facility: Building2,
  prediction: BrainCircuit,
  hospital: Building2,
  doctor: Stethoscope,
  route: Bus,
  stop: MapPin,
  station: TrainFront,
  train: TrainFront,
  complaint: ClipboardList,
};

interface AssistantTurn {
  id: string;
  query: string;
  createdAt: string;
  response?: AssistantResponse;
  error?: string;
}

type PlaceState = "idle" | "loading" | "empty" | "error";
type LocationState = "idle" | "requesting" | "granted" | "manual" | "denied" | "error";

function makeTurnId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function readHistory(): AssistantTurn[] {
  try {
    const stored = sessionStorage.getItem(HISTORY_KEY);
    if (!stored) return [];
    const parsed: unknown = JSON.parse(stored);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter(
        (item): item is AssistantTurn =>
          typeof item === "object" &&
          item !== null &&
          typeof (item as AssistantTurn).id === "string" &&
          typeof (item as AssistantTurn).query === "string" &&
          typeof (item as AssistantTurn).createdAt === "string",
      )
      .slice(-MAX_HISTORY_TURNS);
  } catch {
    return [];
  }
}

function LoadingAnswer() {
  return (
    <div className="flex items-center gap-3 text-sm text-slate-500" role="status">
      <span className="flex gap-1" aria-hidden="true">
        <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500 [animation-delay:-0.2s]" />
        <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500 [animation-delay:-0.1s]" />
        <span className="h-2 w-2 animate-bounce rounded-full bg-brand-500" />
      </span>
      Checking SevaTrack records…
    </div>
  );
}

function AssistantCardView({ card }: { card: AssistantCard }) {
  const sourceUrl = safeExternalUrl(card.source_url);
  const Icon = CARD_ICONS[card.type];
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700">
          <Icon className="h-5 w-5" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <Link to={card.href} className="font-semibold text-slate-900 hover:text-brand-700">
            {card.title}
          </Link>
          {card.subtitle ? <p className="mt-0.5 text-sm text-slate-500">{card.subtitle}</p> : null}
        </div>
        <Link
          to={card.href}
          className="shrink-0 rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-brand-700"
          aria-label={`Open ${card.title}`}
        >
          <ExternalLink className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {card.data_origin ? <OriginBadge origin={card.data_origin} /> : null}
        {card.verification_status ? (
          <VerificationBadge status={card.verification_status} />
        ) : null}
        {card.distance_km !== null && card.distance_km !== undefined ? (
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-600">
            {card.distance_km.toFixed(2)} km straight-line
          </span>
        ) : null}
      </div>

      {card.facts.length ? (
        <dl className="mt-3 grid gap-2 rounded-xl bg-slate-50 px-3 py-2.5 sm:grid-cols-2">
          {card.facts.map((fact) => (
            <div key={`${fact.label}-${fact.value}`} className="min-w-0">
              <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                {fact.label}
              </dt>
              <dd className="break-words text-sm text-slate-700">{fact.value}</dd>
            </div>
          ))}
        </dl>
      ) : null}

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
        {card.source_name ? <span>Source: {card.source_name}</span> : null}
        {sourceUrl ? (
          <a
            href={sourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-semibold text-brand-700 hover:underline"
          >
            Open source
            <ExternalLink className="h-3 w-3" aria-hidden="true" />
          </a>
        ) : null}
      </div>
      {card.disclaimer ? <p className="mt-2 text-xs leading-relaxed text-slate-500">{card.disclaimer}</p> : null}
    </article>
  );
}

function AssistantResponseView({
  response,
  onChooseLocation,
}: {
  response: AssistantResponse;
  onChooseLocation: () => void;
}) {
  const selectedCategory = response.intent
    .replaceAll("_", " ")
    .replace(/^./, (letter) => letter.toUpperCase());
  return (
    <div className="space-y-3">
      <span className="inline-flex rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700 ring-1 ring-inset ring-brand-200">
        {STATE_LABELS[response.state]}
      </span>

      {response.state === "no_results" ? (
        <EmptyState
          title="No matching SevaTrack records"
          description={response.answer}
          action={
            <p className="max-w-md text-xs text-slate-500">
              <span className="sr-only">SevaTrack {selectedCategory} records</span>
              <span aria-hidden="true"> · </span>
          <span>
            This is about SevaTrack records, not the place search.{" "}
            {["hospital", "doctor", "route", "stop", "station", "train"].includes(response.intent) ? (
              "The selected location can be valid even when that category has no nearby records."
            ) : (
              "The selected location can be valid even when no matching record exists there."
            )}
          </span>
            </p>
          }
        />
      ) : response.state === "unsupported" ? (
        <InlineNotice tone="warning" icon={AlertCircle}>
          {response.answer}
        </InlineNotice>
      ) : (
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{response.answer}</p>
      )}

      {response.state === "needs_location" ? (
        <button type="button" className="btn-secondary btn-xs" onClick={onChooseLocation}>
          <MapPin className="h-4 w-4" aria-hidden="true" />
          Choose location
        </button>
      ) : null}
      {response.state === "needs_auth" ? (
        <Link to="/login" className="btn-primary btn-xs">
          Sign in to continue
        </Link>
      ) : null}

      {response.cards.length ? (
        <div className="grid gap-3 xl:grid-cols-2">
          {response.cards.map((card) => (
            <AssistantCardView key={card.id} card={card} />
          ))}
        </div>
      ) : null}

      {response.disclaimer ? (
        <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-900">
          {response.disclaimer}
        </p>
      ) : null}
    </div>
  );
}

export function AssistantPage() {
  const [turns, setTurns] = useState<AssistantTurn[]>(readHistory);
  const [input, setInput] = useState("");
  const [language, setLanguage] = useState<AssistantLanguage>("auto");
  const [displayLanguage, setDisplayLanguage] = useState<"en" | "hi">("en");
  const [loading, setLoading] = useState(false);
  const loadingRef = useRef(false);
  const endRef = useRef<HTMLDivElement | null>(null);
  const locationInputRef = useRef<HTMLInputElement | null>(null);
  const [location, setLocation] = useState<AssistantLocation | null>(null);
  const [radiusKm, setRadiusKm] = useState(25);
  const [locationState, setLocationState] = useState<LocationState>("idle");
  const [locationMessage, setLocationMessage] = useState("");
  const locationRequestRef = useRef(0);
  const [placeQuery, setPlaceQuery] = useState("");
  const [placeResults, setPlaceResults] = useState<PlaceSearchResult[]>([]);
  const [placeState, setPlaceState] = useState<PlaceState>("idle");
  const [placeError, setPlaceError] = useState("");

  const latestResponse = [...turns].reverse().find((turn) => turn.response)?.response;
  const suggestions = latestResponse?.suggestions.length
    ? latestResponse.suggestions
    : DEFAULT_SUGGESTIONS[displayLanguage];

  useEffect(() => {
    const persisted = turns.filter((turn) => turn.response || turn.error).slice(-MAX_HISTORY_TURNS);
    try {
      sessionStorage.setItem(HISTORY_KEY, JSON.stringify(persisted));
    } catch {
      // History is optional when browser storage is unavailable or full.
    }
  }, [turns]);

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === "function") {
      endRef.current.scrollIntoView({ block: "nearest" });
    }
  }, [turns, loading]);

  useEffect(() => {
    const query = placeQuery.trim();
    if (query.length < 2) {
      setPlaceResults([]);
      setPlaceState("idle");
      setPlaceError("");
      return;
    }
    let cancelled = false;
    setPlaceState("loading");
    setPlaceError("");
    const timer = window.setTimeout(() => {
      searchPlaces(query, 5)
        .then((response) => {
          if (cancelled) return;
          setPlaceResults(response.results);
          setPlaceState(response.results.length ? "idle" : "empty");
        })
        .catch((error: unknown) => {
          if (cancelled) return;
          setPlaceResults([]);
          setPlaceError(extractErrorMessage(error));
          setPlaceState("error");
        });
    }, 450);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [placeQuery]);

  async function runQuery(message: string, retryId?: string) {
    const cleaned = message.trim();
    if (!cleaned || loadingRef.current) return;
    loadingRef.current = true;
    setLoading(true);
    setInput("");
    const id = retryId ?? makeTurnId();
    const turn: AssistantTurn = { id, query: cleaned, createdAt: new Date().toISOString() };
    setTurns((current) =>
      retryId
        ? current.map((item) => (item.id === retryId ? turn : item))
        : [...current, turn].slice(-MAX_HISTORY_TURNS),
    );
    try {
      const response = await queryAssistant({
        message: cleaned,
        language,
        location: location ? { ...location, radius_km: radiusKm } : null,
      });
      setTurns((current) =>
        current.map((item) => (item.id === id ? { ...item, response, error: undefined } : item)),
      );
      setDisplayLanguage(response.language);
    } catch (error: unknown) {
      setTurns((current) =>
        current.map((item) =>
          item.id === id ? { ...item, response: undefined, error: extractErrorMessage(error) } : item,
        ),
      );
    } finally {
      loadingRef.current = false;
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void runQuery(input);
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void runQuery(input);
    }
  }

  function requestLocation() {
    if (!navigator.geolocation) {
      setLocationState("error");
      setLocationMessage("This browser does not expose location services. Search for a place instead.");
      return;
    }
    const requestId = ++locationRequestRef.current;
    setLocationState("requesting");
    setLocationMessage("");
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (requestId !== locationRequestRef.current) return;
        const latitude = position.coords.latitude;
        const longitude = position.coords.longitude;
        if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
          setLocationState("error");
          setLocationMessage("Your location could not be determined. Try again or search for a place.");
          return;
        }
        setLocation({
          latitude,
          longitude,
          label: "Your approximate location",
        });
        setLocationState("granted");
        setLocationMessage(
          position.coords.accuracy
            ? `Using your approximate location (±${Math.round(position.coords.accuracy)} m).`
            : "Using your approximate location.",
        );
      },
      (error) => {
        if (requestId !== locationRequestRef.current) return;
        if (error.code === 1 || error.code === error.PERMISSION_DENIED) {
          setLocationState("denied");
          setLocationMessage("Location permission was denied. You can still search for a city or area.");
        } else {
          setLocationState("error");
          setLocationMessage("Your location could not be determined. Try again or search for a place.");
        }
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  function selectPlace(place: PlaceSearchResult) {
    if (!Number.isFinite(place.latitude) || !Number.isFinite(place.longitude)) {
      setPlaceResults([]);
      setPlaceState("error");
      setPlaceError("This location has invalid coordinates. Please choose another result.");
      return;
    }
    locationRequestRef.current += 1;
    setLocation({
      latitude: place.latitude,
      longitude: place.longitude,
      label: place.display_name,
    });
    setLocationState("manual");
    setLocationMessage(`Using ${place.display_name}.`);
    setPlaceQuery("");
    setPlaceResults([]);
    setPlaceState("idle");
    setPlaceError("");
  }

  function clearLocation() {
    locationRequestRef.current += 1;
    setLocation(null);
    setLocationState("idle");
    setLocationMessage("");
    setPlaceQuery("");
    setPlaceResults([]);
    setPlaceState("idle");
    setPlaceError("");
  }

  function chooseLocation() {
    locationInputRef.current?.focus();
    locationInputRef.current?.scrollIntoView?.({ block: "center", behavior: "smooth" });
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-brand-600 to-brand-800 text-white shadow-sm">
            <Sparkles className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-slate-900">Smart Citizen Assistant</h2>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              Ask in English or Hindi. Answers come from existing SevaTrack records, with sources and
              verification labels kept visible.
            </p>
          </div>
        </div>
        <label className="flex items-center gap-2 text-sm font-medium text-slate-600">
          Language
          <select
            className="input w-auto py-2"
            value={language}
            onChange={(event) => {
              const next = event.target.value as AssistantLanguage;
              setLanguage(next);
              if (next !== "auto") setDisplayLanguage(next);
            }}
          >
            <option value="auto">Auto detect</option>
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
          </select>
        </label>
      </div>

      <InlineNotice icon={ShieldCheck}>
        Public answers are read-only. Complaint details require sign-in and are shown only to their owner.
        Distances use stored coordinates; timetables and ML estimates are never presented as live status.
      </InlineNotice>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <section className="card flex h-[42rem] min-h-[34rem] flex-col overflow-hidden" aria-label="Assistant conversation">
          <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
            <div className="flex items-center gap-2">
              <Bot className="h-5 w-5 text-brand-700" aria-hidden="true" />
              <div>
                <h3 className="text-sm font-semibold text-slate-900">SevaTrack Assistant</h3>
                <p className="text-xs text-slate-500">History is kept only for this browser tab session.</p>
              </div>
            </div>
            <button
              type="button"
              className="btn-ghost btn-xs"
              disabled={!turns.length || loading}
              onClick={() => setTurns([])}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Clear
            </button>
          </div>

          <div className="thin-scrollbar flex-1 space-y-5 overflow-y-auto px-4 py-5 sm:px-5" role="log" aria-live="polite">
            {!turns.length ? (
              <div className="flex min-h-full flex-col items-center justify-center text-center">
                <span className="grid h-14 w-14 place-items-center rounded-2xl bg-brand-50 text-brand-700">
                  <Bot className="h-7 w-7" aria-hidden="true" />
                </span>
                <h3 className="mt-4 text-lg font-bold text-slate-900">How can I help you today?</h3>
                <p className="mt-1 max-w-md text-sm text-slate-500">
                  Find public services, check published schedules, understand stored predictions, or track your
                  own complaint after signing in.
                </p>
                <div className="mt-5 grid w-full max-w-xl gap-2 sm:grid-cols-2">
                  {suggestions.map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-left text-sm text-slate-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800"
                      onClick={() => void runQuery(suggestion)}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            {turns.map((turn) => (
              <article key={turn.id} className="space-y-3">
                <div className="ml-auto max-w-[90%] rounded-2xl rounded-br-md bg-brand-700 px-4 py-3 text-sm text-white shadow-sm sm:max-w-[75%]">
                  <p className="whitespace-pre-wrap">{turn.query}</p>
                </div>
                <div className="mr-auto max-w-[95%] rounded-2xl rounded-bl-md border border-slate-200 bg-slate-50 p-4 sm:max-w-[90%]">
                  {turn.response ? (
                    <AssistantResponseView response={turn.response} onChooseLocation={chooseLocation} />
                  ) : turn.error ? (
                    <div role="alert" className="space-y-3">
                      <InlineNotice tone="warning" icon={AlertCircle}>
                        {turn.error}
                      </InlineNotice>
                      <button type="button" className="btn-secondary btn-xs" onClick={() => void runQuery(turn.query, turn.id)}>
                        Try again
                      </button>
                    </div>
                  ) : (
                    <LoadingAnswer />
                  )}
                </div>
              </article>
            ))}
            <div ref={endRef} />
          </div>

          <form onSubmit={handleSubmit} className="border-t border-slate-200 bg-white p-3 sm:p-4">
            <div className="flex items-end gap-2">
              <div className="min-w-0 flex-1">
                <label htmlFor="assistant-message" className="sr-only">
                  Ask the SevaTrack assistant
                </label>
                <textarea
                  id="assistant-message"
                  className="input max-h-32 min-h-[3rem] resize-y py-3"
                  rows={2}
                  maxLength={500}
                  placeholder="Ask about facilities, doctors, routes, trains or your complaint…"
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={handleComposerKeyDown}
                  disabled={loading}
                />
                <p className="mt-1 text-right text-[11px] text-slate-400">Enter to send · Shift+Enter for a new line</p>
              </div>
              <button
                type="submit"
                className="btn-primary h-12 w-12 shrink-0 p-0"
                disabled={loading || !input.trim()}
                aria-label="Send message"
              >
                <Send className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
          </form>
        </section>

        <aside className="space-y-4">
          <section className="card-pad" aria-labelledby="assistant-location-title">
            <div className="flex items-center justify-between gap-2">
              <h3 id="assistant-location-title" className="flex items-center gap-2 font-semibold text-slate-900">
                <MapPin className="h-4 w-4 text-brand-700" aria-hidden="true" />
                Nearby location
              </h3>
              {location ? (
                <button type="button" className="btn-ghost btn-xs" onClick={clearLocation} aria-label="Clear location">
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              ) : null}
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-500">
              Selecting a location never requires a nearby facility. Use it for nearby questions and straight-line
              distance estimates; no-facility messages refer only to SevaTrack records.
            </p>

            {location ? (
              <div className="mt-3 rounded-xl border border-brand-200 bg-brand-50 p-3">
                <p className="break-words text-sm font-semibold text-brand-900">{location.label ?? "Selected location"}</p>
                <p className="mt-1 text-xs text-brand-700">
                  {location.latitude.toFixed(5)}, {location.longitude.toFixed(5)} · {radiusKm} km radius
                </p>
              </div>
            ) : null}

            <button
              type="button"
              className="btn-secondary mt-3 w-full"
              onClick={requestLocation}
              disabled={locationState === "requesting"}
            >
              <LocateFixed className="h-4 w-4" aria-hidden="true" />
              {locationState === "requesting" ? "Requesting location…" : "Use my location"}
            </button>
            {locationMessage ? (
              <p className={`mt-2 text-xs ${locationState === "denied" || locationState === "error" ? "text-amber-700" : "text-emerald-700"}`} role="status">
                {locationMessage}
              </p>
            ) : null}

            <div className="mt-4 border-t border-slate-100 pt-4">
              <label htmlFor="assistant-place-search" className="label">
                Or search a city, locality or address
              </label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
                <input
                  ref={locationInputRef}
                  id="assistant-place-search"
                  type="search"
                  className="input pl-9"
                  placeholder="e.g. Pune"
                  value={placeQuery}
                  onChange={(event) => setPlaceQuery(event.target.value)}
                />
              </div>
              {placeState === "loading" ? <p className="mt-2 text-xs text-slate-500">Searching places…</p> : null}
              {placeState === "empty" ? (
                <p className="mt-2 text-xs text-slate-500" role="status">
                  No matching place found. Check the spelling, add a nearby city, or try a broader area.
                </p>
              ) : null}
              {placeState === "error" ? <p className="mt-2 text-xs text-red-600" role="alert">{placeError}</p> : null}
              {placeResults.length ? (
                <div className="mt-2 space-y-1 rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
                  {placeResults.map((place) => (
                    <button
                      key={`${place.latitude}-${place.longitude}-${place.display_name}`}
                      type="button"
                      className="w-full rounded-lg px-3 py-2 text-left text-xs text-slate-600 hover:bg-slate-50 hover:text-brand-700"
                      onClick={() => selectPlace(place)}
                    >
                      {place.display_name}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>

            <label className="label mt-4" htmlFor="assistant-radius">
              Search radius
            </label>
            <select
              id="assistant-radius"
              className="input"
              value={radiusKm}
              onChange={(event) => setRadiusKm(Number(event.target.value))}
            >
              {[5, 10, 25, 50, 100].map((value) => (
                <option key={value} value={value}>
                  {value} km
                </option>
              ))}
            </select>
          </section>

          <section className="card-pad" aria-labelledby="assistant-suggestions-title">
            <h3 id="assistant-suggestions-title" className="flex items-center gap-2 font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 text-brand-700" aria-hidden="true" />
              Suggested questions
            </h3>
            <div className="mt-3 space-y-2">
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  className="flex w-full items-center justify-between gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-left text-sm text-slate-600 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800 disabled:cursor-not-allowed disabled:opacity-50"
                  onClick={() => void runQuery(suggestion)}
                  disabled={loading}
                >
                  <span>{suggestion}</span>
                  <Send className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                </button>
              ))}
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}
