import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { FacilityImages } from "@/components/FacilityImages";
import {
  deleteFacilityImage,
  listFacilityImages,
  uploadFacilityImage,
} from "@/services/facilityService";
import type { FacilityImage } from "@/types/api";

const authState = { isAdmin: true };

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => authState,
}));

vi.mock("@/services/facilityService", () => ({
  listFacilityImages: vi.fn(),
  uploadFacilityImage: vi.fn(),
  deleteFacilityImage: vi.fn(),
  facilityImageUrl: (facilityId: number, imageId: number) =>
    `http://api.test/api/v1/facilities/${facilityId}/images/${imageId}/content`,
}));

const image: FacilityImage = {
  id: 7,
  facility_id: 12,
  original_filename: "entrance.png",
  content_type: "image/png",
  size_bytes: 2048,
  caption: "Main entrance ramp",
  uploaded_by_id: 3,
  uploaded_by_name: "Admin Rao",
  created_at: "2026-11-21T09:30:00",
};

describe("FacilityImages", () => {
  beforeEach(() => {
    authState.isAdmin = true;
    vi.mocked(listFacilityImages).mockReset().mockResolvedValue([image]);
    vi.mocked(uploadFacilityImage).mockReset();
    vi.mocked(deleteFacilityImage).mockReset();
  });

  it("lists uploaded photos with caption, size and uploader", async () => {
    render(<FacilityImages facilityId={12} />);

    expect(await screen.findByText("Main entrance ramp")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Main entrance ramp" })).toHaveAttribute(
      "src",
      "http://api.test/api/v1/facilities/12/images/7/content",
    );
    expect(screen.getByText(/2 KB/)).toBeInTheDocument();
    expect(screen.getByText(/Admin Rao/)).toBeInTheDocument();
    expect(screen.getByText("1 photos")).toBeInTheDocument();
  });

  it("uploads a selected file with a caption and refreshes the list", async () => {
    vi.mocked(uploadFacilityImage).mockResolvedValue(image);
    render(<FacilityImages facilityId={12} />);
    await screen.findByText("Main entrance ramp");
    vi.mocked(listFacilityImages).mockClear();

    const file = new File(["png"], "photo.png", { type: "image/png" });
    fireEvent.change(screen.getByLabelText("Image file"), { target: { files: [file] } });
    fireEvent.change(screen.getByLabelText("Caption (optional)"), {
      target: { value: "New ramp" },
    });
    fireEvent.click(screen.getByRole("button", { name: /upload/i }));

    await waitFor(() =>
      expect(vi.mocked(uploadFacilityImage)).toHaveBeenCalledWith(12, file, "New ramp"),
    );
    await waitFor(() => expect(vi.mocked(listFacilityImages)).toHaveBeenCalledWith(12));
  });

  it("deletes a photo for administrators", async () => {
    vi.mocked(deleteFacilityImage).mockResolvedValue(undefined);
    render(<FacilityImages facilityId={12} />);
    await screen.findByText("Main entrance ramp");

    fireEvent.click(screen.getByRole("button", { name: "Delete photo entrance.png" }));

    await waitFor(() => expect(vi.mocked(deleteFacilityImage)).toHaveBeenCalledWith(12, 7));
  });

  it("hides upload and delete controls from non-administrators", async () => {
    authState.isAdmin = false;
    render(<FacilityImages facilityId={12} />);
    await screen.findByText("Main entrance ramp");

    expect(screen.queryByLabelText("Image file")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /delete photo/i })).not.toBeInTheDocument();
  });

  it("shows an empty state when no photos exist", async () => {
    vi.mocked(listFacilityImages).mockResolvedValue([]);
    render(<FacilityImages facilityId={12} />);

    expect(
      await screen.findByText("No facility photos have been uploaded yet."),
    ).toBeInTheDocument();
  });
});
