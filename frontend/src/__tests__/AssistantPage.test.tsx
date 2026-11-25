import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AssistantPage } from "@/pages/AssistantPage";
import { queryAssistant } from "@/services/assistantService";
import { searchPlaces } from "@/services/geoService";
import type { AssistantResponse, PlaceSearchResponse } from "@/types/api";

vi.mock("@/services/assistantService", () => ({ queryAssistant: vi.fn() }));
vi.mock("@/services/geoService", () => ({ searchPlaces: vi.fn() }));

const mockedQuery = vi.mocked(queryAssistant);
const mockedSearchPlaces = vi.mocked(searchPlaces);
const HISTORY_KEY = "sevatrack.assistant.history.v1";

const groundedResponse: AssistantResponse = {
  state: "answered",
  language: "en",
  intent: "facility",
  answer: "I found one matching facility record. Its origin and verification status are shown below.",
  cards: [
    {
      type: "facility",
      id: "facility-1",
      title: "Pune Test General Hospital",
      subtitle: "Government Hospital · Pune",
      href: "/facilities/1",
      facts: [{ label: "Distance", value: "0.25 km" }],
      source_name: "Test Official Registry",
      source_url: "https://registry.example.gov.in/facilities/1",
      data_origin: "official",
      verification_status: "unverified",
      distance_km: 0.25,
      disclaimer: "Availability is a stored ML estimate, not live status.",
    },
  ],
  suggestions: ["Show hospitals near me"],
  disclaimer: "No result is invented when the database has no matching record.",
};

const placeResponse: PlaceSearchResponse = {
  query: "Pune",
  cached: false,
  results: [
    {
      display_name: "Pune, Maharashtra, India",
      name: "Pune",
      latitude: 18.5204,
      longitude: 73.8567,
      category: "boundary",
      place_type: "administrative",
      city: "Pune",
      district: "Pune",
      state: "Maharashtra",
      importance: 0.8,
    },
  ],
};

const LUCKNOW_PLACES = {
  Lucknow: {
    query: "Lucknow",
    label: "Lucknow, Uttar Pradesh, India",
    latitude: 26.8381,
    longitude: 80.9346001,
  },
  "Gomti Nagar": {
    query: "Gomti Nagar, Lucknow",
    label: "Gomti Nagar, Lucknow, Uttar Pradesh, 226010, India",
    latitude: 26.8528761,
    longitude: 80.9988505,
  },
  Hazratganj: {
    query: "Hazratganj, Lucknow",
    label: "Hazratganj, Lucknow, Uttar Pradesh, India",
    latitude: 26.8475285,
    longitude: 80.9432003,
  },
};

function lucknowPlaceResponse(query: string): PlaceSearchResponse {
  const place =
    Object.values(LUCKNOW_PLACES).find((item) => item.query === query) ?? LUCKNOW_PLACES.Lucknow;
  return {
    query,
    cached: false,
    results: [
      {
        display_name: place.label,
        name: place.label.split(",")[0],
        latitude: place.latitude,
        longitude: place.longitude,
        category: "place",
        place_type: "locality",
        city: "Lucknow",
        district: "Lucknow",
        state: "Uttar Pradesh",
        importance: 0.5,
      },
    ],
  };
}

function renderPage() {
  return render(
    <MemoryRouter>
      <AssistantPage />
    </MemoryRouter>,
  );
}

function stubGeolocation(
  implementation: (success: PositionCallback, error?: PositionErrorCallback | null) => void,
) {
  const getCurrentPosition = vi.fn(implementation);
  Object.defineProperty(navigator, "geolocation", {
    configurable: true,
    value: { getCurrentPosition },
  });
  return getCurrentPosition;
}

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  mockedQuery.mockResolvedValue(groundedResponse);
  mockedSearchPlaces.mockResolvedValue(placeResponse);
});

describe("AssistantPage", () => {
  it("shows loading, grounded cards, provenance and source links, then saves session history", async () => {
    let finish!: (response: AssistantResponse) => void;
    mockedQuery.mockReturnValue(
      new Promise((resolve) => {
        finish = resolve;
      }),
    );
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getAllByRole("button", { name: "Find a cardiologist" })[0]);
    expect(screen.getByRole("status")).toHaveTextContent("Checking SevaTrack records");

    await act(async () => finish(groundedResponse));

    expect(await screen.findByText(groundedResponse.answer)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Pune Test General Hospital" })).toHaveAttribute(
      "href",
      "/facilities/1",
    );
    expect(screen.getByText("Official source")).toBeInTheDocument();
    expect(screen.getByText("Unverified")).toBeInTheDocument();
    expect(screen.getByText("0.25 km straight-line")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /open source/i })).toHaveAttribute(
      "href",
      "https://registry.example.gov.in/facilities/1",
    );
    expect(mockedQuery).toHaveBeenCalledWith({
      message: "Find a cardiologist",
      language: "auto",
      location: null,
    });
    expect(sessionStorage.getItem(HISTORY_KEY)).toContain("Pune Test General Hospital");
  });

  it("renders API errors and retries the same question without duplicating the user turn", async () => {
    mockedQuery.mockRejectedValueOnce(new Error("Cannot reach the SevaTrack API"));
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByLabelText(/ask the sevatrack assistant/i), "Show facilities in Pune");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the SevaTrack API");
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText(groundedResponse.answer)).toBeInTheDocument();
    expect(mockedQuery).toHaveBeenCalledTimes(2);
    expect(screen.getAllByText("Show facilities in Pune")).toHaveLength(1);
  });

  it("shows explicit no-result and sign-in-required states", async () => {
    mockedQuery.mockResolvedValueOnce({
      state: "no_results",
      language: "en",
      intent: "facility",
      answer: "No matching facility records were found.",
      cards: [],
      suggestions: ["Show facilities near me"],
      disclaimer: "The assistant does not invent a record.",
    });
    const user = userEvent.setup();
    const view = renderPage();

    await user.type(screen.getByLabelText(/ask the sevatrack assistant/i), "Show facilities in Atlantis");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByRole("heading", { name: "No matching SevaTrack records" })).toBeInTheDocument();
    expect(screen.getByText(/This is about SevaTrack records, not the place search/)).toBeInTheDocument();
    expect(screen.queryByText("Pune Test General Hospital")).not.toBeInTheDocument();

    view.unmount();
    sessionStorage.clear();
    mockedQuery.mockResolvedValueOnce({
      state: "needs_auth",
      language: "en",
      intent: "complaint",
      answer: "Sign in to check complaint status.",
      cards: [],
      suggestions: [],
    });
    renderPage();
    await user.type(screen.getByLabelText(/ask the sevatrack assistant/i), "Check complaint ST-20261124-ABC123");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByRole("link", { name: "Sign in to continue" })).toHaveAttribute("href", "/login");
  });

  it("requests browser location only after explicit consent and handles denial", async () => {
    const getCurrentPosition = stubGeolocation((_success, error) => {
      error?.({
        code: 1,
        message: "denied",
        PERMISSION_DENIED: 1,
        POSITION_UNAVAILABLE: 2,
        TIMEOUT: 3,
      } as unknown as GeolocationPositionError);
    });
    const user = userEvent.setup();
    renderPage();

    expect(getCurrentPosition).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: /use my location/i }));
    expect(getCurrentPosition).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(/location permission was denied/i)).toBeInTheDocument();
    expect(mockedSearchPlaces).not.toHaveBeenCalled();
  });

  it("keeps manual location selection available after browser permission is denied", async () => {
    stubGeolocation((_success, error) => {
      error?.({
        code: 1,
        message: "denied",
        PERMISSION_DENIED: 1,
        POSITION_UNAVAILABLE: 2,
        TIMEOUT: 3,
      } as unknown as GeolocationPositionError);
    });
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: /use my location/i }));
    expect(await screen.findByText(/location permission was denied/i)).toBeInTheDocument();
    expect(screen.getByRole("searchbox", { name: /or search a city, locality or address/i })).toBeEnabled();

    await user.type(screen.getByLabelText(/or search a city, locality or address/i), "Lucknow");
    mockedSearchPlaces.mockResolvedValue(lucknowPlaceResponse("Lucknow"));
    const place = await screen.findByRole("button", { name: LUCKNOW_PLACES.Lucknow.label });
    await user.click(place);

    expect(screen.getByText(/^Lucknow,/)).toBeInTheDocument();
    expect(screen.getByText(/26\.83810, 80\.93460.*25 km radius/)).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Show hospitals near me" })[0]);
    await waitFor(() =>
      expect(mockedQuery).toHaveBeenCalledWith(
        expect.objectContaining({
          location: expect.objectContaining({
            latitude: 26.8381,
            longitude: 80.9346001,
            label: expect.stringMatching(/^Lucknow,/),
          }),
        }),
      ),
    );
  });

  it("uses granted coordinates for nearby questions", async () => {
    stubGeolocation((success) => {
      success({
        coords: { latitude: 18.52, longitude: 73.85, accuracy: 40 },
        timestamp: Date.now(),
      } as unknown as GeolocationPosition);
    });
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: /use my location/i }));
    expect(await screen.findByText(/using your approximate location/i)).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Show hospitals near me" })[0]);

    await waitFor(() =>
      expect(mockedQuery).toHaveBeenCalledWith({
        message: "Show hospitals near me",
        language: "auto",
        location: {
          latitude: 18.52,
          longitude: 73.85,
          label: "Your approximate location",
          radius_km: 25,
        },
      }),
    );
  });

  it("supports manual place search without inventing coordinates", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByLabelText(/or search a city, locality or address/i), "Pune");
    const place = await screen.findByRole("button", { name: "Pune, Maharashtra, India" });
    expect(mockedSearchPlaces).toHaveBeenCalledWith("Pune", 5);
    await user.click(place);
    expect(screen.getByText("Pune, Maharashtra, India")).toBeInTheDocument();

    await user.type(screen.getByLabelText(/ask the sevatrack assistant/i), "Show facilities near me");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    await waitFor(() =>
      expect(mockedQuery).toHaveBeenCalledWith(
        expect.objectContaining({
          location: {
            latitude: 18.5204,
            longitude: 73.8567,
            label: "Pune, Maharashtra, India",
            radius_km: 25,
          },
        }),
      ),
    );
  });

  it.each(Object.entries(LUCKNOW_PLACES))(
    "selects $0 and sends its coordinates without requiring a facility record",
    async (_name, place) => {
      mockedSearchPlaces.mockResolvedValue(lucknowPlaceResponse(place.query));
      const user = userEvent.setup();
      renderPage();

      await user.type(screen.getByLabelText(/or search a city, locality or address/i), place.query);
      const result = await screen.findByRole("button", { name: place.label });
      expect(mockedSearchPlaces).toHaveBeenCalledWith(place.query, 5);
      await user.click(result);
      expect(screen.getByText(place.label)).toBeInTheDocument();

      await user.type(screen.getByLabelText(/ask the sevatrack assistant/i), "Show facilities near me");
      await user.click(screen.getByRole("button", { name: "Send message" }));
      await waitFor(() =>
        expect(mockedQuery).toHaveBeenCalledWith({
          message: "Show facilities near me",
          language: "auto",
          location: {
            latitude: place.latitude,
            longitude: place.longitude,
            label: place.label,
            radius_km: 25,
          },
        }),
      );
      expect(screen.queryByText(/no matching sevatrack records/i)).not.toBeInTheDocument();
    },
  );

  it("shows separate empty and network-error messages for place search", async () => {
    mockedSearchPlaces.mockResolvedValueOnce({ query: "Atlantis", cached: false, results: [] });
    const user = userEvent.setup();
    renderPage();

    const placeInput = screen.getByLabelText(/or search a city, locality or address/i);
    await user.type(placeInput, "Atlantis");
    expect(await screen.findByText(/no matching place found/i)).toHaveTextContent(
      /check the spelling, add a nearby city/i,
    );
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();

    mockedSearchPlaces.mockRejectedValueOnce(new Error("Cannot reach the SevaTrack API"));
    await user.clear(placeInput);
    await user.type(placeInput, "Lucknow");
    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the SevaTrack API");
    expect(screen.queryByText(/no matching place found/i)).not.toBeInTheDocument();
  });

  it("switches suggested questions and answers to Hindi", async () => {
    mockedQuery.mockResolvedValueOnce({
      state: "needs_location",
      language: "hi",
      intent: "hospital",
      answer: "कृपया अपना स्थान चुनें।",
      cards: [],
      suggestions: ["मेरे पास के अस्पताल दिखाओ"],
    });
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByLabelText("Language"), "hi");
    await user.click(screen.getAllByRole("button", { name: "मेरे पास के अस्पताल दिखाओ" })[0]);

    expect(await screen.findByText("कृपया अपना स्थान चुनें।")).toBeInTheDocument();
    expect(mockedQuery).toHaveBeenCalledWith({
      message: "मेरे पास के अस्पताल दिखाओ",
      language: "hi",
      location: null,
    });
    expect(screen.getByRole("button", { name: "Choose location" })).toBeInTheDocument();
  });

  it("restores and clears conversation history from session storage", async () => {
    sessionStorage.setItem(
      HISTORY_KEY,
      JSON.stringify([
        {
          id: "saved-turn",
          query: "Show facilities in Pune",
          createdAt: "2026-11-24T00:00:00Z",
          response: groundedResponse,
        },
      ]),
    );
    const user = userEvent.setup();
    renderPage();

    expect(screen.getByText("Show facilities in Pune")).toBeInTheDocument();
    expect(screen.getByText(groundedResponse.answer)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.getByText("How can I help you today?")).toBeInTheDocument();
    expect(sessionStorage.getItem(HISTORY_KEY)).toBe("[]");
  });
});
