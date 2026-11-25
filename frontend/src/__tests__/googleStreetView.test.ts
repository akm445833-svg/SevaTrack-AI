import { afterEach, describe, expect, it, vi } from "vitest";
import {
  openStreetView,
  resetStreetViewLoader,
  StreetViewConfigError,
  StreetViewDeniedError,
  StreetViewLoadError,
  StreetViewQuotaError,
  StreetViewUnavailableError,
} from "@/services/googleStreetView";

function makeElement() {
  const element = document.createElement("div");
  document.body.appendChild(element);
  return element;
}

function installGoogleApi(panoramaId: string | null) {
  const panorama = { setVisible: vi.fn() };
  const getPanorama = vi.fn(
    (
      _request: { location: { lat: number; lng: number }; radius: number },
      callback: (data: { location?: { pano?: string } } | null, status: string) => void,
    ) =>
      callback(
        { location: panoramaId ? { pano: panoramaId } : undefined },
        panoramaId ? "OK" : "ZERO_RESULTS",
      ),
  );
  const createPanorama = vi.fn(
    class {
      setVisible = panorama.setVisible;
    },
  );
  const streetViewLibrary = {
    StreetViewService: class {
      getPanorama = getPanorama;
    },
    StreetViewPanorama: createPanorama,
    StreetViewStatus: { OK: "OK", ZERO_RESULTS: "ZERO_RESULTS" },
  };
  const google = {
    maps: {
      importLibrary: vi.fn().mockResolvedValue(streetViewLibrary),
    },
  };
  Object.defineProperty(window, "google", {
    configurable: true,
    value: google,
  });
  return { getPanorama, createPanorama, panorama };
}

function installGoogleApiWithStatus(status: string) {
  const getPanorama = vi.fn(
    (
      _request: { location: { lat: number; lng: number }; radius: number },
      callback: (data: null, status: string) => void,
    ) => callback(null, status),
  );
  const createPanorama = vi.fn();
  Object.defineProperty(window, "google", {
    configurable: true,
    value: {
      maps: {
        importLibrary: vi.fn().mockResolvedValue({
          StreetViewService: class {
            getPanorama = getPanorama;
          },
          StreetViewPanorama: createPanorama,
          StreetViewStatus: { OK: "OK", ZERO_RESULTS: "ZERO_RESULTS" },
        }),
      },
    },
  });
  return { getPanorama, createPanorama };
}

afterEach(() => {
  delete window.google;
  resetStreetViewLoader();
  document.body.replaceChildren();
  vi.unstubAllEnvs();
});

describe("Google Street View availability", () => {
  it("loads the Maps API before importing its Street View library", async () => {
    vi.stubEnv("VITE_GOOGLE_MAPS_API_KEY", "restricted-browser-key");
    const { getPanorama, createPanorama } = installGoogleApi("pano-123");
    delete window.google;

    const opening = openStreetView(makeElement(), 18.52, 73.85);
    const script = document.querySelector<HTMLScriptElement>(
      'script[data-sevatrack-google-maps="true"]',
    );
    expect(script?.src).toContain("key=restricted-browser-key");
    Object.defineProperty(window, "google", {
      configurable: true,
      value: {
        maps: {
          importLibrary: vi.fn().mockResolvedValue({
            StreetViewService: class {
              getPanorama = getPanorama;
            },
            StreetViewPanorama: createPanorama,
            StreetViewStatus: { OK: "OK", ZERO_RESULTS: "ZERO_RESULTS" },
          }),
        },
      },
    });
    script?.dispatchEvent(new Event("load"));

    await opening;
    expect(getPanorama).toHaveBeenCalled();
    expect(createPanorama).toHaveBeenCalled();
  });

  it("checks imagery before constructing a panorama and reports zero results", async () => {
    const { getPanorama, createPanorama } = installGoogleApi(null);

    await expect(openStreetView(makeElement(), 18.52, 73.85)).rejects.toBeInstanceOf(
      StreetViewUnavailableError,
    );

    expect(getPanorama).toHaveBeenCalledWith(
      { location: { lat: 18.52, lng: 73.85 }, radius: 100 },
      expect.any(Function),
    );
    expect(createPanorama).not.toHaveBeenCalled();
  });

  it("opens the panorama only after the provider confirms coverage", async () => {
    const { createPanorama, panorama } = installGoogleApi("pano-123");
    const dispose = await openStreetView(makeElement(), 18.52, 73.85);

    expect(createPanorama).toHaveBeenCalledWith(
      expect.any(HTMLElement),
      expect.objectContaining({ pano: "pano-123", clickToGo: true, zoomControl: true }),
    );
    dispose();
    expect(panorama.setVisible).toHaveBeenCalledWith(false);
  });

  it("distinguishes quota errors from missing imagery", async () => {
    const { createPanorama } = installGoogleApiWithStatus("OVER_QUERY_LIMIT");

    await expect(openStreetView(makeElement(), 18.52, 73.85)).rejects.toBeInstanceOf(
      StreetViewQuotaError,
    );
    expect(createPanorama).not.toHaveBeenCalled();
  });

  it("distinguishes a rejected API key", async () => {
    const { createPanorama } = installGoogleApiWithStatus("REQUEST_DENIED");

    await expect(openStreetView(makeElement(), 18.52, 73.85)).rejects.toBeInstanceOf(
      StreetViewDeniedError,
    );
    expect(createPanorama).not.toHaveBeenCalled();
  });

  it("reports a configuration error when no API key is set", async () => {
    vi.stubEnv("VITE_GOOGLE_MAPS_API_KEY", "");
    delete window.google;

    await expect(openStreetView(makeElement(), 18.52, 73.85)).rejects.toBeInstanceOf(
      StreetViewConfigError,
    );
  });

  it("removes a failed script so a later attempt can retry", async () => {
    vi.stubEnv("VITE_GOOGLE_MAPS_API_KEY", "restricted-browser-key");
    delete window.google;

    const failed = openStreetView(makeElement(), 18.52, 73.85);
    const firstScript = document.querySelector<HTMLScriptElement>(
      'script[data-sevatrack-google-maps="true"]',
    );
    firstScript?.dispatchEvent(new Event("error"));
    await expect(failed).rejects.toBeInstanceOf(StreetViewLoadError);
    expect(
      document.querySelector('script[data-sevatrack-google-maps="true"]'),
    ).toBeNull();

    installGoogleApi("pano-retry");
    const dispose = await openStreetView(makeElement(), 18.52, 73.85);
    expect(dispose).toBeTypeOf("function");
  });
});
