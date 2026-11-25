import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import {
  openStreetView,
  StreetViewUnavailableError,
} from "@/services/googleStreetView";

interface StreetViewPanelProps {
  latitude: number;
  longitude: number;
  label: string;
  onClose: () => void;
}

type ViewState = "checking" | "available" | "unavailable" | "error";

function waitForVisibleSize(
  element: HTMLElement,
  timeoutMs = 4000,
): { promise: Promise<void>; cancel: () => void } {
  let settled = false;
  let cancel = () => {};
  const promise = new Promise<void>((resolve, reject) => {
    let timer: number | undefined;
    let observer: ResizeObserver | undefined;
    const ready = () =>
      element.isConnected && element.offsetWidth > 0 && element.offsetHeight > 0;
    const cleanup = () => {
      observer?.disconnect();
      if (timer !== undefined) window.clearTimeout(timer);
    };
    const finish = (action: () => void) => {
      if (settled) return;
      settled = true;
      cleanup();
      action();
    };
    cancel = () =>
      finish(() => reject(new Error("Street View check was cancelled.")));

    if (ready()) {
      finish(resolve);
      return;
    }
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(() => {
        if (ready()) finish(resolve);
      });
      observer.observe(element);
    }
    timer = window.setTimeout(
      () =>
        finish(() =>
          reject(
            new Error(
              "The Street View panel is not visible. Open it again when the page is shown.",
            ),
          ),
        ),
      timeoutMs,
    );
  });
  return { promise, cancel: () => cancel() };
}

function errorMessage(cause: unknown): string {
  const name = cause instanceof Error ? cause.name : "";
  if (name === "StreetViewQuotaError") {
    return "Google Street View quota has been reached. Please try again later.";
  }
  if (name === "StreetViewDeniedError") {
    return (
      "Google Street View rejected this request. The API key may be invalid, " +
      "restricted incorrectly, or Street View may not be enabled for it."
    );
  }
  if (name === "StreetViewConfigError" || name === "StreetViewLoadError") {
    return cause instanceof Error ? cause.message : "Street View could not be opened.";
  }
  return cause instanceof Error
    ? cause.message
    : "Street View could not be opened. Please try again.";
}

export function StreetViewPanel({
  latitude,
  longitude,
  label,
  onClose,
}: StreetViewPanelProps) {
  const panoramaElement = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<ViewState>("checking");
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    let dispose: (() => void) | undefined;
    setState("checking");
    setError("");

    const element = panoramaElement.current;
    if (!element) return undefined;

    const wait = waitForVisibleSize(element);
    wait.promise
      .then(() => {
        if (cancelled) return undefined;
        return openStreetView(element, latitude, longitude);
      })
      .then((closePanorama) => {
        if (!closePanorama) return;
        if (cancelled) {
          closePanorama();
          return;
        }
        dispose = closePanorama;
        setState("available");
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        if (
          cause instanceof StreetViewUnavailableError ||
          (cause instanceof Error && cause.name === "StreetViewUnavailableError")
        ) {
          setState("unavailable");
          return;
        }
        setError(errorMessage(cause));
        setState("error");
      });

    return () => {
      cancelled = true;
      wait.cancel();
      dispose?.();
    };
  }, [latitude, longitude]);

  return (
    <section className="card-pad space-y-3" aria-label="Google Street View">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Street View</h3>
          <p className="text-xs text-slate-500">{label}</p>
        </div>
        <button
          type="button"
          className="btn-ghost -mr-2 -mt-2"
          onClick={onClose}
          aria-label="Close Street View"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      {state === "checking" ? (
        <p className="rounded-lg bg-slate-50 p-3 text-sm text-slate-600" role="status">
          Checking for Street View imagery…
        </p>
      ) : null}
      {state === "unavailable" ? (
        <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800" role="status">
          No Google Street View imagery is available near this location.
        </p>
      ) : null}
      {state === "error" ? (
        <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700" role="alert">
          {error}
        </p>
      ) : null}
      {state === "checking" || state === "available" ? (
        <div
          ref={panoramaElement}
          className="h-64 w-full overflow-hidden rounded-lg bg-slate-100 sm:h-80"
          aria-label="Interactive Google Street View panorama"
        />
      ) : null}
      {state === "available" ? (
        <p className="text-[11px] text-slate-500">
          Imagery and Google attribution are provided by Google Maps. Coverage varies by location.
        </p>
      ) : null}
    </section>
  );
}
