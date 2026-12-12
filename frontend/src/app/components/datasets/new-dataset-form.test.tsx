import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import JSZip from "jszip";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { toast } from "sonner";
import { NewDatasetForm } from "./new-dataset-form";
import { API_BASE_URL } from "../../api/config";
import { server } from "../../../test/msw/server";
import { db } from "../../../test/msw/db";
import { renderWithUser } from "../../../test/render";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

type User = ReturnType<typeof renderWithUser>["user"];

function folderFiles(paths: string[]) {
  return paths.map((path) => {
    const file = new File([`img:${path}`], path.split("/").pop()!, { type: "image/jpeg" });
    Object.defineProperty(file, "webkitRelativePath", { value: path });
    return file;
  });
}

const AUTO_FILES = ["zwierzeta/cat/1.jpg", "zwierzeta/cat/2.jpg", "zwierzeta/dog/1.jpg"];
const MANUAL_FILES = ["zbior/tr/cat/1.jpg", "zbior/va/cat/1.jpg", "zbior/te/cat/1.jpg", "zbior/adv/cat/1.jpg"];

async function fillFirstStep(user: User, container: HTMLElement, name: string, paths: string[]) {
  await user.type(screen.getByLabelText("Nazwa datasetu"), name);
  const folderInput = container.querySelector<HTMLInputElement>('input[type="file"]')!;
  await user.upload(folderInput, folderFiles(paths));
}

async function selectFolder(user: User, comboboxIndex: number, folder: string) {
  await user.click(screen.getAllByRole("combobox")[comboboxIndex]);
  await user.click(await screen.findByRole("option", { name: folder }));
}

async function uploadedZip() {
  const zipBlob = new Blob(db.datasetChunks.map((chunk) => chunk.data));
  return JSZip.loadAsync(new Uint8Array(await zipBlob.arrayBuffer()));
}

async function uploadedZipEntries() {
  const zip = await uploadedZip();
  return Object.values(zip.files).filter((f) => !f.dir).map((f) => f.name).sort();
}

describe("NewDatasetForm - dodawanie datasetu", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("powinien wymagać nazwy i folderu przed przejściem dalej", async () => {
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Dalej" })).toBeDisabled();

    await fillFirstStep(user, container, "Zwierzęta", AUTO_FILES);

    expect(screen.getByText("Wykryte pliki: 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Dalej" })).toBeEnabled();
  });

  it("powinien utworzyć dataset z podziałem automatycznym i wysłać ZIP z zachowaną strukturą folderów", async () => {
    const onSuccess = vi.fn();
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={onSuccess} />);

    await fillFirstStep(user, container, "Zwierzęta", AUTO_FILES);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(onSuccess).toHaveBeenCalledTimes(1));
    expect(db.createdDatasets).toEqual([{
      name: "Zwierzęta",
      splitMethod: "auto",
      splitConfig: { trainRatio: 70, valRatio: 15, testRatio: 15 },
      isAttacked: false,
    }]);
    expect(db.datasetChunks).toHaveLength(1);
    expect(db.datasetChunks[0]).toMatchObject({ id: "ds-new-1", fileName: "zwierzeta.zip", chunkIndex: 0, totalChunks: 1 });
    expect(await uploadedZipEntries()).toEqual([...AUTO_FILES].sort());
    expect(toast.success).toHaveBeenCalledWith("Dataset dodany pomyślnie!");
  });

  it("powinien podzielić duży ZIP na fragmenty po 5 MB, które po złożeniu dają poprawne archiwum", async () => {
    const onSuccess = vi.fn();
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={onSuccess} />);
    const big = new File([new Uint8Array(6 * 1024 * 1024).fill(7)], "big.jpg", { type: "image/jpeg" });
    Object.defineProperty(big, "webkitRelativePath", { value: "duzy/cat/big.jpg" });

    await user.type(screen.getByLabelText("Nazwa datasetu"), "Duży");
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, [big, ...folderFiles(["duzy/dog/1.jpg"])]);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(onSuccess).toHaveBeenCalledTimes(1));
    expect(db.datasetChunks.map((c) => [c.chunkIndex, c.totalChunks])).toEqual([[0, 2], [1, 2]]);
    expect(db.datasetChunks[0].data.size).toBe(5 * 1024 * 1024);
    const zip = await uploadedZip();
    expect((await zip.file("duzy/cat/big.jpg")!.async("uint8array")).length).toBe(6 * 1024 * 1024);
    expect(await zip.file("duzy/dog/1.jpg")!.async("string")).toBe("img:duzy/dog/1.jpg");
    expect(toast.success).toHaveBeenCalledWith("Dataset dodany pomyślnie!");
  });

  it("nie powinien tworzyć datasetu, gdy pliki przekraczają maksymalny rozmiar", async () => {
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={vi.fn()} />);
    const [huge] = folderFiles(["ogromny/cat/1.jpg"]);
    Object.defineProperty(huge, "size", { value: 11 * 1024 ** 3 });

    await user.type(screen.getByLabelText("Nazwa datasetu"), "Ogromny");
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, [huge]);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Dataset jest za duży. Maksymalny rozmiar to 9.8 GB."));
    expect(db.createdDatasets).toEqual([]);
    expect(db.datasetChunks).toEqual([]);
  });

  it("powinien wysłać zmienione proporcje podziału", async () => {
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={vi.fn()} />);

    await fillFirstStep(user, container, "Proporcje", AUTO_FILES);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    const [train, val, test] = screen.getAllByRole("spinbutton");
    for (const [input, value] of [[train, "80"], [val, "10"], [test, "10"]] as const) {
      await user.clear(input);
      await user.type(input, value);
    }
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(db.createdDatasets).toHaveLength(1));
    expect(db.createdDatasets[0].splitConfig).toEqual({ trainRatio: 80, valRatio: 10, testRatio: 10 });
  });

  it("powinien wysłać foldery wybrane przy ręcznym podziale", async () => {
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={vi.fn()} />);

    await fillFirstStep(user, container, "Ręczny", MANUAL_FILES.slice(0, 3));
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByLabelText(/Ręczny podział/));
    await selectFolder(user, 0, "tr");
    await selectFolder(user, 1, "va");
    await selectFolder(user, 2, "te");
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(db.createdDatasets).toHaveLength(1));
    expect(db.createdDatasets[0]).toMatchObject({
      splitMethod: "manual",
      splitConfig: { manualTrainFolder: "tr", manualValFolder: "va", manualTestFolder: "te" },
      isAttacked: false,
    });
  });

  it("dla zaatakowanego datasetu powinien wymusić ręczny podział z folderem attacked_test", async () => {
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={vi.fn()} />);

    await fillFirstStep(user, container, "Zaatakowany", MANUAL_FILES);
    await user.click(screen.getByLabelText(/Ten dataset jest już zaatakowany/));
    await user.click(screen.getByRole("button", { name: "Dalej" }));

    expect(screen.queryByLabelText(/Automatyczny podział/)).not.toBeInTheDocument();
    await selectFolder(user, 0, "tr");
    await selectFolder(user, 1, "va");
    await selectFolder(user, 2, "te");
    await selectFolder(user, 3, "adv");
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(db.createdDatasets).toHaveLength(1));
    expect(db.createdDatasets[0]).toMatchObject({
      splitMethod: "manual",
      isAttacked: true,
      splitConfig: { manualTrainFolder: "tr", manualValFolder: "va", manualTestFolder: "te", manualAttackedTestFolder: "adv" },
    });
  });

  it("powinien pokazać błąd przetwarzania zwrócony przez backend po scaleniu ZIP-a", async () => {
    server.use(http.post(`${API_BASE_URL}/api/upload`, () =>
      HttpResponse.json({ status: "failed", error: "Nie znaleziono żadnych zdjęć w przesłanym pliku ZIP." })));
    const onSuccess = vi.fn();
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={onSuccess} />);

    await fillFirstStep(user, container, "Pusty", AUTO_FILES);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie znaleziono żadnych zdjęć w przesłanym pliku ZIP."));
    expect(onSuccess).toHaveBeenCalled();
  });

  it("nie powinien wysyłać plików, gdy utworzenie datasetu się nie powiedzie", async () => {
    server.use(http.post(`${API_BASE_URL}/api/datasets`, () => HttpResponse.json({ detail: "Nie udało się utworzyć datasetu." }, { status: 500 })));
    const onSuccess = vi.fn();
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={onSuccess} />);

    await fillFirstStep(user, container, "Błąd", AUTO_FILES);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się utworzyć datasetu."));
    expect(db.datasetChunks).toEqual([]);
    expect(onSuccess).not.toHaveBeenCalled();
  });

  it("powinien oznaczyć dataset jako nieudany, gdy wysyłanie fragmentu się nie powiedzie", async () => {
    server.use(http.post(`${API_BASE_URL}/api/upload`, () =>
      HttpResponse.json({ detail: "Błąd zapisu fragmentu: brak miejsca" }, { status: 500 })));
    const onSuccess = vi.fn();
    const { user, container } = renderWithUser(<NewDatasetForm onSuccess={onSuccess} />);

    await fillFirstStep(user, container, "Przerwany", AUTO_FILES);
    await user.click(screen.getByRole("button", { name: "Dalej" }));
    await user.click(screen.getByRole("button", { name: "Zakończ" }));

    await waitFor(() => expect(onSuccess).toHaveBeenCalledTimes(1));
    expect(toast.error).toHaveBeenCalledWith("Błąd zapisu fragmentu: brak miejsca");
    expect(db.datasets[0]).toMatchObject({ datasetId: "ds-new-1", status: "failed", error: "Błąd zapisu fragmentu: brak miejsca" });
  });
});
