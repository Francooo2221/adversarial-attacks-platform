import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { toast } from "sonner";
import { CustomModels } from "./custom-models";
import { API_BASE_URL } from "../../api/config";
import { server } from "../../../test/msw/server";
import { db, seed } from "../../../test/msw/db";
import { renderWithUser } from "../../../test/render";
import { customModel } from "../../../test/msw/fixtures";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

const MB = 1024 * 1024;

function modelFile(name: string, sizeBytes: number) {
  return new File([new Uint8Array(sizeBytes)], name, { type: "application/octet-stream" });
}

async function openUploadDialog(user: ReturnType<typeof renderWithUser>["user"]) {
  await user.click(screen.getByRole("button", { name: /Dodaj Model/ }));
  return screen.findByRole("dialog");
}

describe("CustomModels - modele użytkownika", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("powinien pokazać pusty stan, gdy nie ma modeli", async () => {
    renderWithUser(<CustomModels />);

    expect(await screen.findByText("Brak modeli")).toBeInTheDocument();
  });

  it("powinien wyświetlić listę modeli z nazwą i plikiem", async () => {
    seed({ customModels: [customModel] });

    renderWithUser(<CustomModels />);

    expect(await screen.findByText("Mój ResNet")).toBeInTheDocument();
    expect(screen.getByText("resnet.pt")).toBeInTheDocument();
  });

  it("powinien usunąć model i odświeżyć listę", async () => {
    seed({ customModels: [customModel] });
    const { user } = renderWithUser(<CustomModels />);

    await user.click(await screen.findByRole("button", { name: /Usuń/ }));
    await user.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Usuń" }));

    expect(await screen.findByText("Brak modeli")).toBeInTheDocument();
    expect(toast.success).toHaveBeenCalledWith("Model usunięty.");
  });

  it("powinien pokazać błąd, gdy lista modeli nie może zostać pobrana", async () => {
    server.use(http.get(`${API_BASE_URL}/api/custom-models`, () => HttpResponse.json({}, { status: 500 })));

    renderWithUser(<CustomModels />);

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się pobrać listy modeli."));
  });

  it("powinien wysłać plik modelu w częściach po 5 MB i dodać model do listy", async () => {
    const { user } = renderWithUser(<CustomModels />);
    await screen.findByText("Brak modeli");

    const dialog = await openUploadDialog(user);
    await user.type(within(dialog).getByLabelText("Nazwa modelu"), "Duży model");
    await user.upload(within(dialog).getByLabelText(/Plik modelu/), modelFile("big.pt", 11 * MB));
    await user.click(within(dialog).getByRole("button", { name: "Dodaj model" }));

    expect(await screen.findByText("Duży model")).toBeInTheDocument();
    expect(db.modelChunks.map((c) => [c.chunkIndex, c.totalChunks, c.size])).toEqual([
      [0, 3, 5 * MB],
      [1, 3, 5 * MB],
      [2, 3, 1 * MB],
    ]);
    expect(new Set(db.modelChunks.map((c) => c.id))).toEqual(new Set(["model-new"]));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("powinien wymagać nazwy modelu przed wysyłką", async () => {
    const { user } = renderWithUser(<CustomModels />);
    await screen.findByText("Brak modeli");

    const dialog = await openUploadDialog(user);
    await user.upload(within(dialog).getByLabelText(/Plik modelu/), modelFile("a.pt", 10));
    await user.click(within(dialog).getByRole("button", { name: "Dodaj model" }));

    expect(toast.error).toHaveBeenCalledWith("Podaj nazwę modelu.");
    expect(db.modelChunks).toEqual([]);
  });

  it("powinien pokazać komunikat backendu, gdy plik ma złe rozszerzenie", async () => {
    server.use(http.post(`${API_BASE_URL}/api/models/upload`, () =>
      HttpResponse.json({ detail: "Dozwolone są tylko pliki .pt lub .pth" }, { status: 400 })));
    const { user } = renderWithUser(<CustomModels />);
    await screen.findByText("Brak modeli");

    const dialog = await openUploadDialog(user);
    await user.type(within(dialog).getByLabelText("Nazwa modelu"), "Zły plik");
    await user.upload(within(dialog).getByLabelText(/Plik modelu/), modelFile("model.pt", 10));
    await user.click(within(dialog).getByRole("button", { name: "Dodaj model" }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Dozwolone są tylko pliki .pt lub .pth"));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});
