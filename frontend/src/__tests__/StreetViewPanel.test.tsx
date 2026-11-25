import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StreetViewPanel } from "@/components/StreetViewPanel";
import {
  openStreetView,
  StreetViewUnavailableError,
} from "@/services/googleStreetView";

vi.mock("@/services/googleStreetView", () => {
  class MockStreetViewUnavailableError extends Error {}
  return {
    openStreetView: vi.fn(),
    StreetViewUnavailableError: MockStreetViewUnavailableError,
  };
});

describe("StreetViewPanel", () => {
  beforeEach(() => {
    vi.mocked(openStreetView).mockReset();
  });

  it("opens an interactive panorama for the selected coordinates", async () => {
    vi.mocked(openStreetView).mockResolvedValue(vi.fn());
    render(
      <StreetViewPanel
        latitude={18.52}
        longitude={73.85}
        label="Pune facility"
        onClose={vi.fn()}
      />,
    );

    expect(await screen.findByLabelText("Interactive Google Street View panorama")).toBeVisible();
    expect(openStreetView).toHaveBeenCalledWith(
      expect.any(HTMLElement),
      18.52,
      73.85,
    );
    expect(screen.getByText(/Google attribution/i)).toBeInTheDocument();
  });

  it("reports when imagery is unavailable", async () => {
    vi.mocked(openStreetView).mockRejectedValue(new StreetViewUnavailableError());
    render(
      <StreetViewPanel
        latitude={18.52}
        longitude={73.85}
        label="Pune facility"
        onClose={vi.fn()}
      />,
    );

    expect(
      await screen.findByText(/No Google Street View imagery is available near this location/i),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Interactive Google Street View panorama")).not.toBeInTheDocument();
  });

  it("surfaces API configuration errors and closes the viewer", async () => {
    vi.mocked(openStreetView).mockRejectedValue(
      new Error("Google Street View is not configured for this deployment."),
    );
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(
      <StreetViewPanel
        latitude={18.52}
        longitude={73.85}
        label="Pune facility"
        onClose={onClose}
      />,
    );

    expect(
      await screen.findByText(/Street View is not configured/i),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Close Street View" }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("shows quota-specific guidance instead of a generic failure", async () => {
    const quota = new Error("quota");
    quota.name = "StreetViewQuotaError";
    vi.mocked(openStreetView).mockRejectedValue(quota);
    render(
      <StreetViewPanel
        latitude={18.52}
        longitude={73.85}
        label="Pune facility"
        onClose={vi.fn()}
      />,
    );

    expect(await screen.findByText(/quota has been reached/i)).toBeInTheDocument();
  });

  it("disposes the previous panorama when the coordinates change", async () => {
    const firstClose = vi.fn();
    const secondClose = vi.fn();
    vi.mocked(openStreetView)
      .mockResolvedValueOnce(firstClose)
      .mockResolvedValueOnce(secondClose);
    const { rerender } = render(
      <StreetViewPanel
        latitude={18.52}
        longitude={73.85}
        label="Pune facility"
        onClose={vi.fn()}
      />,
    );

    await screen.findByLabelText("Interactive Google Street View panorama");
    rerender(
      <StreetViewPanel
        latitude={19.07}
        longitude={72.87}
        label="Mumbai facility"
        onClose={vi.fn()}
      />,
    );

    await waitFor(() => expect(openStreetView).toHaveBeenCalledTimes(2));
    expect(firstClose).toHaveBeenCalledTimes(1);
    expect(vi.mocked(openStreetView).mock.calls[1][1]).toBe(19.07);
  });

  it("disposes the panorama when the panel unmounts", async () => {
    const close = vi.fn();
    vi.mocked(openStreetView).mockResolvedValue(close);
    const { unmount } = render(
      <StreetViewPanel
        latitude={18.52}
        longitude={73.85}
        label="Pune facility"
        onClose={vi.fn()}
      />,
    );

    await screen.findByLabelText("Interactive Google Street View panorama");
    unmount();
    expect(close).toHaveBeenCalledTimes(1);
  });
});
