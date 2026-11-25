interface GooglePanorama {
  setVisible(visible: boolean): void;
}

interface GooglePanoramaData {
  location?: {
    pano?: string;
  };
}

interface GoogleStreetViewLibrary {
  StreetViewService: new () => {
    getPanorama(request: {
      location: { lat: number; lng: number };
      radius: number;
    }, callback: (
      data: GooglePanoramaData | null,
      status: string,
    ) => void): void;
  };
  StreetViewPanorama: new (
    element: HTMLElement,
    options: Record<string, unknown>,
  ) => GooglePanorama;
  StreetViewStatus: { OK: string; ZERO_RESULTS: string };
}

interface GoogleStreetViewApi {
  maps: {
    importLibrary(name: "streetView"): Promise<GoogleStreetViewLibrary>;
  };
}

declare global {
  interface Window {
    google?: GoogleStreetViewApi;
  }
}

export class StreetViewUnavailableError extends Error {
  constructor() {
    super("No Google Street View imagery is available near this location.");
    this.name = "StreetViewUnavailableError";
  }
}

export class StreetViewConfigError extends Error {
  constructor(message = "Google Street View is not configured for this deployment.") {
    super(message);
    this.name = "StreetViewConfigError";
  }
}

export class StreetViewLoadError extends Error {
  constructor(message = "Google Street View could not be loaded. Please try again.") {
    super(message);
    this.name = "StreetViewLoadError";
  }
}

export class StreetViewQuotaError extends Error {
  constructor() {
    super("Google Street View quota has been reached. Please try again later.");
    this.name = "StreetViewQuotaError";
  }
}

export class StreetViewDeniedError extends Error {
  constructor() {
    super(
      "Google Street View rejected this request. The API key may be invalid, " +
        "restricted incorrectly, or Street View may not be enabled for it.",
    );
    this.name = "StreetViewDeniedError";
  }
}

const SCRIPT_SELECTOR = 'script[data-sevatrack-google-maps="true"]';
const SCRIPT_TIMEOUT_MS = 15000;

let mapsApiPromise: Promise<GoogleStreetViewApi> | undefined;

function removeGoogleMapsScripts(): void {
  document.querySelectorAll(SCRIPT_SELECTOR).forEach((script) => script.remove());
}

export function resetStreetViewLoader(): void {
  mapsApiPromise = undefined;
  removeGoogleMapsScripts();
}

function loadGoogleMapsApi(): Promise<GoogleStreetViewApi> {
  if (window.google?.maps?.importLibrary) {
    return Promise.resolve(window.google);
  }

  const apiKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY?.trim();
  if (!apiKey) {
    return Promise.reject(new StreetViewConfigError());
  }

  if (!mapsApiPromise) {
    mapsApiPromise = new Promise((resolve, reject) => {
      // A previous attempt may have left a failed script behind; clear it so a
      // retry starts from a clean document.
      removeGoogleMapsScripts();
      const script = document.createElement("script");
      script.async = true;
      script.defer = true;
      script.dataset.sevatrackGoogleMaps = "true";
      script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(apiKey)}&v=weekly`;

      let settled = false;
      const finish = (action: () => void) => {
        if (settled) return;
        settled = true;
        window.clearTimeout(timer);
        action();
      };
      const fail = (error: Error) => {
        mapsApiPromise = undefined;
        script.remove();
        finish(() => reject(error));
      };

      const timer = window.setTimeout(() => {
        fail(new StreetViewLoadError("Google Maps JavaScript API timed out."));
      }, SCRIPT_TIMEOUT_MS);

      script.onload = () => {
        if (window.google?.maps?.importLibrary) {
          finish(() => resolve(window.google as GoogleStreetViewApi));
        } else {
          fail(
            new StreetViewConfigError(
              "Google Maps JavaScript API loaded without the Street View library. " +
                "Check the API key and enabled APIs.",
            ),
          );
        }
      };
      script.onerror = () => {
        fail(new StreetViewLoadError("Google Maps JavaScript API could not be loaded."));
      };
      document.head.appendChild(script);
    });
  }
  return mapsApiPromise;
}

function errorForStatus(status: string): Error {
  switch (status) {
    case "ZERO_RESULTS":
      return new StreetViewUnavailableError();
    case "OVER_QUERY_LIMIT":
    case "OVER_DAILY_LIMIT":
      return new StreetViewQuotaError();
    case "REQUEST_DENIED":
      return new StreetViewDeniedError();
    case "INVALID_REQUEST":
      return new StreetViewConfigError(
        "Google Street View rejected the request. Check the API key restrictions " +
          "and that the Street View Static API is enabled.",
      );
    default:
      return new StreetViewLoadError(
        "Google Street View could not check this location. Please try again.",
      );
  }
}

export async function openStreetView(
  element: HTMLElement,
  latitude: number,
  longitude: number,
): Promise<() => void> {
  if (!element.isConnected) {
    throw new StreetViewLoadError("The Street View container is no longer on the page.");
  }

  const google = await loadGoogleMapsApi();
  let streetView: GoogleStreetViewLibrary;
  try {
    streetView = await google.maps.importLibrary("streetView");
  } catch {
    throw new StreetViewLoadError(
      "Google Street View library could not be loaded. Please try again.",
    );
  }

  const response = await new Promise<GooglePanoramaData>((resolve, reject) => {
    new streetView.StreetViewService().getPanorama(
      {
        location: { lat: latitude, lng: longitude },
        radius: 100,
      },
      (data, status) => {
        if (status === streetView.StreetViewStatus.OK && data?.location?.pano) {
          resolve(data);
          return;
        }
        reject(errorForStatus(status));
      },
    );
  });

  const panoramaId = response.location?.pano;
  if (!panoramaId) {
    throw new StreetViewUnavailableError();
  }

  const panorama = new streetView.StreetViewPanorama(element, {
    pano: panoramaId,
    addressControl: true,
    clickToGo: true,
    fullscreenControl: true,
    linksControl: true,
    motionTrackingControl: false,
    panControl: true,
    scrollwheel: true,
    zoomControl: true,
  });

  return () => {
    try {
      panorama.setVisible(false);
    } finally {
      // Remove any DOM injected into this dedicated container so a later
      // coordinate change starts from a clean element.
      element.replaceChildren();
    }
  };
}
