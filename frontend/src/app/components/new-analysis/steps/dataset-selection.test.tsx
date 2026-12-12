import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { toast } from "sonner";
import { SelectDataset } from "./dataset-selection";
import { API_BASE_URL } from "../../../api/config";
import { server } from "../../../../test/msw/server";
import { seed } from "../../../../test/msw/db";
import { renderWithUser } from "../../../../test/render";
import { attackedDataset, failedDataset, processingDataset, readyDataset } from "../../../../test/msw/fixtures";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

describe("SelectDataset - wybór datasetu w kreatorze", () => {
  it("powinien przekazać id i flagę isAttacked wybranego datasetu", async () => {
    seed({ datasets: [readyDataset, attackedDataset] });
    const onDatasetChange = vi.fn();
    const { user } = renderWithUser(<SelectDataset selectedDatasetId="" onDatasetChange={onDatasetChange} />);

    await user.click(await screen.findByLabelText(new RegExp(attackedDataset.name)));

    expect(onDatasetChange).toHaveBeenCalledWith(attackedDataset.datasetId, true);
  });

  it("powinien zablokować datasety przetwarzane i z błędem", async () => {
    seed({ datasets: [readyDataset, processingDataset, failedDataset] });

    renderWithUser(<SelectDataset selectedDatasetId="" onDatasetChange={vi.fn()} />);

    await screen.findByText(readyDataset.name);
    const [ready, processing, failed] = screen.getAllByRole("radio");
    expect(ready).toBeEnabled();
    expect(processing).toBeDisabled();
    expect(failed).toBeDisabled();
  });

  it("powinien zaznaczyć dataset wybrany wcześniej", async () => {
    seed({ datasets: [readyDataset, attackedDataset] });

    renderWithUser(<SelectDataset selectedDatasetId={readyDataset.datasetId} onDatasetChange={vi.fn()} />);

    await screen.findByText(readyDataset.name);
    expect(screen.getAllByRole("radio")[0]).toBeChecked();
  });

  it("powinien pokazać błąd, gdy nie uda się pobrać datasetów", async () => {
    server.use(http.get(`${API_BASE_URL}/api/datasets`, () => HttpResponse.error()));

    renderWithUser(<SelectDataset selectedDatasetId="" onDatasetChange={vi.fn()} />);

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się pobrać listy datasetów."));
  });
});
