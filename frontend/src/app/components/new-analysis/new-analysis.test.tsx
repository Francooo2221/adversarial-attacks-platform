import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, it, describe, vi, beforeAll, beforeEach } from "vitest";
import { toast } from "sonner";
import { NewAnalysis } from "./new-analysis";
import { loadModelsAndAttacks } from "./constants";
import { API_BASE_URL } from "../../api/config";
import { server } from "../../../test/msw/server";
import { db, seed } from "../../../test/msw/db";
import { renderWithRouter } from "../../../test/render";
import { attackedDataset, customModel, processingDataset, readyDataset } from "../../../test/msw/fixtures";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

type User = ReturnType<typeof renderWithRouter>["user"];

function renderWizard() {
  return renderWithRouter(<NewAnalysis />);
}

async function chooseDataset(user: User, name: string) {
  await user.click(await screen.findByLabelText(new RegExp(name)));
  await user.click(screen.getByRole("button", { name: /dalej/i }));
}

async function chooseModel(user: User, optionName: RegExp) {
  await screen.findByText("Wybierz model analizy");
  await user.click(screen.getByRole("combobox"));
  await user.click(await screen.findByRole("option", { name: optionName }));
}

async function chooseAttack(user: User, optionName: RegExp) {
  await user.click(screen.getByRole("combobox"));
  await user.click(await screen.findByRole("option", { name: optionName }));
}

describe("NewAnalysis - kreator analizy", () => {
  beforeAll(async () => {
    await loadModelsAndAttacks();
  });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("powinien wyświetlić pierwszy krok z tytułem 'Wybierz dataset'", async () => {
    renderWizard();
    expect(await screen.findByText("Wybierz dataset")).toBeInTheDocument();
  });

  it("powinien mieć zablokowany przycisk 'Dalej', dopóki nie wybrano datasetu", async () => {
    renderWizard();
    await screen.findByText(/Brak dostępnych datasetów/i);
    expect(screen.getByRole("button", { name: /dalej/i })).toBeDisabled();
  });

  it("przycisk 'Wstecz' powinien być zablokowany w pierwszym kroku", async () => {
    renderWizard();
    await screen.findByText(/Brak dostępnych datasetów/i);
    expect(screen.getByRole("button", { name: /wstecz/i })).toBeDisabled();
  });

  it("powinien przejść do kroku wyboru modelu po wybraniu datasetu z listy", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);

    expect(await screen.findByText("Wybierz model analizy")).toBeInTheDocument();
  });

  it("nie powinien pozwolić wybrać datasetu, który jest jeszcze przetwarzany", async () => {
    seed({ datasets: [processingDataset] });
    const { user } = renderWizard();

    await user.click(await screen.findByLabelText(new RegExp(processingDataset.name)));

    expect(screen.getByRole("button", { name: /dalej/i })).toBeDisabled();
  });

  it("powinien odblokować krok ataku dopiero po wybraniu modelu", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await screen.findByText("Wybierz model analizy");
    expect(screen.getByRole("button", { name: /dalej/i })).toBeDisabled();

    await chooseModel(user, /ResNet-18/);
    expect(screen.getByRole("button", { name: /dalej/i })).toBeEnabled();
  });

  it("dla modelu wbudowanego powinien zawsze wysłać zadanie z treningiem i przejść do listy zadań", async () => {
    seed({ datasets: [readyDataset] });
    const { user, router } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    expect(screen.queryByRole("checkbox", { name: /wytrenować/i })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await screen.findByText("Wybierz typ ataku adwersarialnego");
    expect(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ })).toBeDisabled();
    await chooseAttack(user, /Fast Gradient Sign Method/);
    await user.type(screen.getByLabelText(/Nazwa analizy/), "Mój test FGSM");
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(router.state.location.pathname).toBe("/tasks"));
    expect(db.createdTasks).toEqual([{
      name: "Mój test FGSM",
      model: "resnet18",
      attack: "FGSM",
      attackParams: { epsilon: 0.1 },
      datasetId: readyDataset.datasetId,
      trainModel: true,
      trainingMode: "finetune",
      epochs: 3,
      learningRate: 0.0001,
    }]);
    expect(toast.success).toHaveBeenCalledWith("Zadanie utworzone pomyślnie!");
  });

  it("powinien wysłać zmienione parametry ataku", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await chooseAttack(user, /Square Attack/);
    const iterations = screen.getByLabelText("Liczba iteracji");
    expect(iterations).toHaveValue(100);
    await user.clear(iterations);
    await user.type(iterations, "250");
    const epsilon = screen.getByLabelText("Epsilon");
    await user.clear(epsilon);
    await user.type(epsilon, "0.05");
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(db.createdTasks).toHaveLength(1));
    expect(db.createdTasks[0]).toMatchObject({ attack: "SQUARE", attackParams: { epsilon: 0.05, num_iters: 250 } });
  });

  it("powinien zablokować start analizy przy niepoprawnym parametrze ataku", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await chooseAttack(user, /Square Attack/);
    const iterations = screen.getByLabelText("Liczba iteracji");
    await user.clear(iterations);
    await user.type(iterations, "2.5");

    expect(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: /Przywróć domyślne/ }));

    expect(screen.getByLabelText("Liczba iteracji")).toHaveValue(100);
    expect(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ })).toBeEnabled();
  });

  it("powinien wysłać liczbę zamrożonych warstw, gdy zaznaczono mrożenie", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("checkbox", { name: /Zamroź początkowe warstwy/i }));
    const freezeLayers = screen.getByLabelText(/Liczba zamrożonych warstw/i);
    await user.clear(freezeLayers);
    await user.type(freezeLayers, "15");
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await chooseAttack(user, /Fast Gradient Sign Method/);
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(db.createdTasks).toHaveLength(1));
    expect(db.createdTasks[0]).toMatchObject({ model: "resnet18", trainModel: true, freezeLayers: 15 });
  });

  it("powinien zablokować przejście dalej przy pustej liczbie zamrożonych warstw", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("checkbox", { name: /Zamroź początkowe warstwy/i }));
    await user.clear(screen.getByLabelText(/Liczba zamrożonych warstw/i));

    expect(screen.getByRole("button", { name: /dalej/i })).toBeDisabled();
  });

  it("dla modelu wbudowanego powinien oferować tylko fine-tuning i pełne uczenie", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);

    expect(screen.getAllByRole("radio")).toHaveLength(2);
    expect(screen.getByRole("radio", { name: /Fine-tuning/ })).toBeChecked();
    expect(screen.getByRole("radio", { name: /Pełne uczenie/ })).toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: /już w pełni wyuczony/ })).not.toBeInTheDocument();
  });

  it("dla modelu użytkownika powinien oferować trzy tryby, domyślnie bez treningu", async () => {
    seed({ datasets: [readyDataset], customModels: [customModel] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /Mój ResNet/);

    expect(screen.getAllByRole("radio")).toHaveLength(3);
    expect(screen.getByRole("radio", { name: /już w pełni wyuczony/ })).toBeChecked();
    expect(screen.queryByLabelText(/Liczba epok/i)).not.toBeInTheDocument();
  });

  it("po zmianie modelu wbudowanego na model użytkownika powinien wrócić do trybu bez treningu", async () => {
    seed({ datasets: [readyDataset], customModels: [customModel] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("radio", { name: /Pełne uczenie/ }));
    await chooseModel(user, /Mój ResNet/);

    expect(screen.getByRole("radio", { name: /już w pełni wyuczony/ })).toBeChecked();
    expect(screen.queryByLabelText(/Liczba epok/i)).not.toBeInTheDocument();

    await chooseModel(user, /ResNet-18/);

    expect(screen.getByRole("radio", { name: /Fine-tuning/ })).toBeChecked();
    expect(screen.getByLabelText(/Liczba epok/i)).toHaveValue(3);
  });

  it("powinien zachować wybrany tryb przy zmianie między modelami tego samego rodzaju", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("radio", { name: /Pełne uczenie/ }));
    await chooseModel(user, /MobileNet-V2/);

    expect(screen.getByRole("radio", { name: /Pełne uczenie/ })).toBeChecked();
    expect(screen.getByLabelText(/Liczba epok/i)).toHaveValue(20);
  });

  it("powinien wysłać pełne uczenie z domyślnymi parametrami i bez mrożenia warstw", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("checkbox", { name: /Zamroź początkowe warstwy/i }));
    await user.click(screen.getByRole("radio", { name: /Pełne uczenie/ }));
    expect(screen.queryByRole("checkbox", { name: /Zamroź początkowe warstwy/i })).not.toBeInTheDocument();
    expect(screen.getByLabelText(/Liczba epok/i)).toHaveValue(20);
    expect(screen.getByLabelText(/Learning rate/i)).toHaveValue(0.001);
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await chooseAttack(user, /Fast Gradient Sign Method/);
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(db.createdTasks).toHaveLength(1));
    expect(db.createdTasks[0]).toMatchObject({ trainModel: true, trainingMode: "full", epochs: 20, learningRate: 0.001 });
    expect(db.createdTasks[0]).not.toHaveProperty("freezeLayers");
  });

  it("powinien przywrócić domyślne parametry fine-tuningu po powrocie z pełnego uczenia", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("radio", { name: /Pełne uczenie/ }));
    await user.click(screen.getByRole("radio", { name: /Fine-tuning/ }));

    expect(screen.getByLabelText(/Liczba epok/i)).toHaveValue(3);
    expect(screen.getByLabelText(/Learning rate/i)).toHaveValue(0.0001);
  });

  it("powinien wysłać parametry treningu, gdy wybrano fine-tuning modelu użytkownika", async () => {
    seed({ datasets: [readyDataset], customModels: [customModel] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /Mój ResNet/);
    await user.click(screen.getByRole("radio", { name: /Fine-tuning/ }));
    const epochs = screen.getByLabelText(/epok/i);
    await user.clear(epochs);
    await user.type(epochs, "5");
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    expect(await screen.findByText(/Wybrany atak zostanie użyty do oceny modelu po zakończeniu treningu/)).toBeInTheDocument();
    await chooseAttack(user, /Square Attack/);
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(db.createdTasks).toHaveLength(1));
    expect(db.createdTasks[0]).toMatchObject({
      model: `custom:${customModel.modelId}`,
      attack: "SQUARE",
      trainModel: true,
      trainingMode: "finetune",
      epochs: 5,
      learningRate: 0.0001,
    });
  });

  it("dla zaatakowanego datasetu powinien pominąć wybór ataku i wysłać attack = null", async () => {
    seed({ datasets: [attackedDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, attackedDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("button", { name: /dalej/i }));

    expect(await screen.findByText("Podsumowanie analizy")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(db.createdTasks).toHaveLength(1));
    expect(db.createdTasks[0]).toMatchObject({ attack: null, datasetId: attackedDataset.datasetId });
  });

  it("powinien oferować modele użytkownika z prefiksem 'custom:'", async () => {
    seed({ datasets: [readyDataset], customModels: [customModel] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /Mój ResNet/);
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await chooseAttack(user, /Fast Gradient Sign Method/);
    await user.click(screen.getByRole("button", { name: /Rozpocznij analizę/ }));

    await waitFor(() => expect(db.createdTasks).toHaveLength(1));
    expect(db.createdTasks[0]).toMatchObject({ model: `custom:${customModel.modelId}`, trainModel: false });
    expect(db.createdTasks[0]).not.toHaveProperty("trainingMode");
  });

  it("powinien zostać na kreatorze i pokazać błąd, gdy backend odrzuci zadanie", async () => {
    server.use(http.post(`${API_BASE_URL}/api/tasks`, () => HttpResponse.json({ detail: "Nieznany atak" }, { status: 400 })));
    seed({ datasets: [readyDataset] });
    const { user, router } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await chooseAttack(user, /Fast Gradient Sign Method/);
    await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Wystąpił błąd podczas procesowania."));
    expect(router.state.location.pathname).toBe("/");
  });

  it("powinien wrócić do poprzedniego kroku z zachowanym wyborem modelu", async () => {
    seed({ datasets: [readyDataset] });
    const { user } = renderWizard();

    await chooseDataset(user, readyDataset.name);
    await chooseModel(user, /ResNet-18/);
    await user.click(screen.getByRole("button", { name: /dalej/i }));
    await user.click(screen.getByRole("button", { name: /wstecz/i }));

    expect(await screen.findByText("Wybierz model analizy")).toBeInTheDocument();
    expect(screen.getByText(/Wybrany model:/)).toBeInTheDocument();
  });

  describe("paginacja listy datasetów", () => {
    const manyDatasets = Array.from({ length: 8 }, (_, i) => ({
      ...readyDataset,
      datasetId: `ds-page-${i + 1}`,
      name: `Zbiór ${i + 1}`,
    }));

    function paginationButtons(page: number, total: number) {
      const [prev, next] = within(screen.getByText(`Strona ${page} z ${total}`).parentElement!).getAllByRole("button");
      return { prev, next };
    }

    it("nie powinien pokazywać paginacji, gdy datasety mieszczą się na jednej stronie", async () => {
      seed({ datasets: manyDatasets.slice(0, 6) });
      renderWizard();

      await screen.findByLabelText(/Zbiór 6/);

      expect(screen.queryByText(/Strona \d+ z \d+/)).not.toBeInTheDocument();
    });

    it("powinien pokazać 6 datasetów na pierwszej stronie i resztę na drugiej", async () => {
      seed({ datasets: manyDatasets });
      const { user } = renderWizard();

      await screen.findByLabelText(/Zbiór 1/);
      expect(screen.getAllByRole("radio")).toHaveLength(6);
      expect(screen.queryByLabelText(/Zbiór 7/)).not.toBeInTheDocument();
      const { prev, next } = paginationButtons(1, 2);
      expect(prev).toBeDisabled();
      expect(next).toBeEnabled();

      await user.click(next);

      expect(screen.getByText("Strona 2 z 2")).toBeInTheDocument();
      expect(screen.getAllByRole("radio")).toHaveLength(2);
      expect(screen.getByLabelText(/Zbiór 7/)).toBeInTheDocument();
      expect(screen.queryByLabelText(/Zbiór 1/)).not.toBeInTheDocument();
      expect(paginationButtons(2, 2).next).toBeDisabled();

      await user.click(paginationButtons(2, 2).prev);

      expect(screen.getByText("Strona 1 z 2")).toBeInTheDocument();
      expect(screen.getByLabelText(/Zbiór 1/)).toBeInTheDocument();
    });

    it("powinien pozwolić wybrać dataset z drugiej strony i wysłać jego ID", async () => {
      seed({ datasets: manyDatasets });
      const { user } = renderWizard();

      await screen.findByLabelText(/Zbiór 1/);
      await user.click(paginationButtons(1, 2).next);
      await chooseDataset(user, "Zbiór 8");
      await chooseModel(user, /ResNet-18/);
      await user.click(screen.getByRole("button", { name: /dalej/i }));
      await chooseAttack(user, /Fast Gradient Sign Method/);
      await user.click(screen.getByRole("button", { name: /Rozpocznij trening i analizę/ }));

      await waitFor(() => expect(db.createdTasks).toHaveLength(1));
      expect(db.createdTasks[0].datasetId).toBe("ds-page-8");
    });

    it("wyszukiwanie powinno wrócić na pierwszą stronę i ukryć paginację przy jednym wyniku", async () => {
      seed({ datasets: manyDatasets });
      const { user } = renderWizard();

      await screen.findByLabelText(/Zbiór 1/);
      await user.click(paginationButtons(1, 2).next);
      await user.type(screen.getByPlaceholderText(/Szukaj datasetu/), "Zbiór 3");

      expect(screen.getAllByRole("radio")).toHaveLength(1);
      expect(screen.getByLabelText(/Zbiór 3/)).toBeInTheDocument();
      expect(screen.queryByText(/Strona \d+ z \d+/)).not.toBeInTheDocument();
    });

    it("powinien pokazać komunikat, gdy wyszukiwanie nic nie znajdzie", async () => {
      seed({ datasets: manyDatasets });
      const { user } = renderWizard();

      await screen.findByLabelText(/Zbiór 1/);
      await user.type(screen.getByPlaceholderText(/Szukaj datasetu/), "nie ma takiego");

      expect(screen.getByText("Brak wyników dla podanej frazy.")).toBeInTheDocument();
      expect(screen.queryAllByRole("radio")).toHaveLength(0);
    });
  });
});
