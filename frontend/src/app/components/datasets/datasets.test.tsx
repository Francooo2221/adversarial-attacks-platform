import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { toast } from "sonner";
import { Datasets } from "./datasets";
import { API_BASE_URL } from "../../api/config";
import { server } from "../../../test/msw/server";
import { seed } from "../../../test/msw/db";
import { renderWithUser } from "../../../test/render";
import { attackedDataset, failedDataset, processingDataset, readyDataset } from "../../../test/msw/fixtures";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

function card(name: string) {
  return screen.getByText(name).closest<HTMLElement>("[data-slot='card']")!;
}

describe("Datasets - lista datasetów", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("powinien pokazać pusty stan, gdy nie ma datasetów", async () => {
    renderWithUser(<Datasets />);

    expect(await screen.findByText("Brak datasetów")).toBeInTheDocument();
  });

  it("powinien pokazać metodę podziału i typ datasetu", async () => {
    seed({ datasets: [readyDataset, attackedDataset] });

    renderWithUser(<Datasets />);

    await screen.findByText(readyDataset.name);
    expect(within(card(readyDataset.name)).getByText("Oryginalny")).toBeInTheDocument();
    expect(within(card(readyDataset.name)).getByText("Metoda podziału: auto")).toBeInTheDocument();
    expect(within(card(attackedDataset.name)).getByText("Zaatakowany")).toBeInTheDocument();
    expect(within(card(attackedDataset.name)).getByText(/Podział: ręczny/)).toBeInTheDocument();
  });

  it("powinien pokazać status przetwarzania i błąd z backendu oraz zablokować pobieranie mappingu", async () => {
    seed({ datasets: [processingDataset, failedDataset] });

    renderWithUser(<Datasets />);

    await screen.findByText(processingDataset.name);
    expect(within(card(processingDataset.name)).getByText("Przetwarzanie...")).toBeInTheDocument();
    expect(within(card(processingDataset.name)).getByRole("button", { name: /Pobierz mapping/ })).toBeDisabled();
    expect(within(card(failedDataset.name)).getByText(failedDataset.error)).toBeInTheDocument();
    expect(within(card(failedDataset.name)).getByRole("button", { name: /Pobierz mapping/ })).toBeDisabled();
  });

  it("powinien pobrać plik mapping CSV gotowego datasetu", async () => {
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    seed({ datasets: [readyDataset] });
    const { user } = renderWithUser(<Datasets />);

    await user.click(await screen.findByRole("button", { name: /Pobierz mapping/ }));

    await waitFor(() => expect(clickSpy).toHaveBeenCalledTimes(1));
    expect((clickSpy.mock.contexts[0] as HTMLAnchorElement).download).toBe(`${readyDataset.datasetId}_mapping.csv`);
    clickSpy.mockRestore();
  });

  it("powinien pokazać błąd, gdy mapping nie istnieje", async () => {
    server.use(http.get(`${API_BASE_URL}/api/datasets/:id/mapping`, () =>
      HttpResponse.json({ detail: "Mapping not found" }, { status: 404 })));
    seed({ datasets: [readyDataset] });
    const { user } = renderWithUser(<Datasets />);

    await user.click(await screen.findByRole("button", { name: /Pobierz mapping/ }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się pobrać pliku mapping."));
  });

  it("powinien pokazać błąd, gdy nie uda się pobrać listy", async () => {
    server.use(http.get(`${API_BASE_URL}/api/datasets`, () => HttpResponse.json({}, { status: 500 })));

    renderWithUser(<Datasets />);

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się pobrać listy datasetów."));
  });

  it("powinien dodać dataset przez okno dialogowe i odświeżyć listę", async () => {
    const { user } = renderWithUser(<Datasets />);
    await screen.findByText("Brak datasetów");

    await user.click(screen.getByRole("button", { name: /Dodaj Dataset/ }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText("Nazwa datasetu"), "Nowe zdjęcia");
    const file = new File(["x"], "1.jpg", { type: "image/jpeg" });
    Object.defineProperty(file, "webkitRelativePath", { value: "nowe/cat/1.jpg" });
    await user.upload(dialog.querySelector<HTMLInputElement>('input[type="file"]')!, file);
    await user.click(within(dialog).getByRole("button", { name: "Dalej" }));
    await user.click(within(dialog).getByRole("button", { name: "Zakończ" }));

    expect(await screen.findByText("Nowe zdjęcia")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(within(card("Nowe zdjęcia")).getByText("Przetwarzanie...")).toBeInTheDocument();
  });
});
