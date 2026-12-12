import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { expect, it, describe, vi, beforeEach } from "vitest";
import { toast } from "sonner";
import { Tasks } from "./tasks";
import { loadModelsAndAttacks } from "../new-analysis/constants";
import { API_BASE_URL } from "../../api/config";
import { server } from "../../../test/msw/server";
import { db, seed } from "../../../test/msw/db";
import { completedTask, failedTask, queuedTask, runningTask, trainingTask } from "../../../test/msw/fixtures";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

function card(taskName: string) {
  return screen.getByText(taskName).closest<HTMLElement>("[data-slot='card']")!;
}

describe("Tasks - Historia analiz", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("powinien wyświetlić stan ładowania na samym początku", () => {
    render(<Tasks />);
    expect(screen.getByText(/Ladowanie zadan/i)).toBeInTheDocument();
  });

  it("powinien wyświetlić listę zadań po pobraniu danych z API", async () => {
    seed({ tasks: [completedTask] });

    render(<Tasks />);

    expect(await screen.findByText("Analiza zakończona")).toBeInTheDocument();
    expect(screen.getByText(/Zakończone/i)).toBeInTheDocument();
  });

  it("powinien wyświetlić badge 'Błąd' i komunikat błędu z workera dla zadania 'failed'", async () => {
    seed({ tasks: [failedTask] });

    render(<Tasks />);

    expect((await screen.findAllByText(/Błąd/i)).length).toBeGreaterThan(0);
    expect(screen.getByText(failedTask.error)).toBeInTheDocument();
    expect(screen.getByText("45%")).toBeInTheDocument();
  });

  it("powinien wyświetlić domyślny komunikat, gdy zadanie 'failed' nie ma opisu błędu", async () => {
    seed({ tasks: [{ ...failedTask, error: undefined }] });

    render(<Tasks />);

    expect(await screen.findByText(/Wystąpił błąd podczas przetwarzania/i)).toBeInTheDocument();
  });

  it("powinien wyświetlić komunikat gdy lista zadań jest pusta", async () => {
    render(<Tasks />);
    expect(await screen.findByText(/Brak zadań do wyświetlenia/i)).toBeInTheDocument();
  });

  it("powinien pokazać parametry ataku na karcie i w szczegółach zadania", async () => {
    await loadModelsAndAttacks();
    seed({ tasks: [{ ...completedTask, attackParams: { epsilon: 0.05 } }] });
    const user = userEvent.setup();

    render(<Tasks />);

    expect(await screen.findByText("Parametry ataku: Epsilon: 0.05")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Zobacz szczegóły/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Parametry ataku")).toBeInTheDocument();
    expect(within(dialog).getByText("Epsilon")).toBeInTheDocument();
    expect(within(dialog).getByText("0.05")).toBeInTheDocument();
  });

  it("powinien pokazać postęp przetwarzania obrazów dla zadania w toku", async () => {
    seed({ tasks: [runningTask] });

    render(<Tasks />);

    expect(await screen.findByText("Przetworzono: 4 / 10 zdjęć")).toBeInTheDocument();
    expect(screen.getByText("40% ewaluacja")).toBeInTheDocument();
    expect(screen.getByText(/W trakcie/)).toBeInTheDocument();
  });

  it("powinien pokazać epokę i loss dla zadania w fazie treningu", async () => {
    seed({ tasks: [trainingTask] });

    render(<Tasks />);

    expect(await screen.findByText("Trening - epoka 1/3")).toBeInTheDocument();
    expect(screen.getByText("Aktualny loss: 0.6931")).toBeInTheDocument();
    expect(screen.getByText("33.3% trening")).toBeInTheDocument();
  });

  it("powinien pokazać dokładność przed i po ataku dla zakończonego zadania", async () => {
    seed({ tasks: [completedTask] });

    render(<Tasks />);

    await screen.findByText("Analiza zakończona");
    const taskCard = card("Analiza zakończona");
    expect(within(taskCard).getByText("Dokładność przed atakiem")).toBeInTheDocument();
    expect(within(taskCard).getByText("87.5%")).toBeInTheDocument();
    expect(within(taskCard).getByText("Dokładność po ataku")).toBeInTheDocument();
    expect(within(taskCard).getByText("12.5%")).toBeInTheDocument();
  });

  it("powinien blokować generowanie raportu dla niezakończonych zadań", async () => {
    seed({ tasks: [queuedTask, completedTask] });

    render(<Tasks />);
    await screen.findByText("Analiza w kolejce");

    expect(within(card("Analiza w kolejce")).getByRole("button", { name: /Generuj raport/ })).toBeDisabled();
    expect(within(card("Analiza zakończona")).getByRole("button", { name: /Generuj raport/ })).toBeEnabled();
  });

  it("powinien wygenerować i pobrać raport PDF zakończonego zadania", async () => {
    const user = userEvent.setup();
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    seed({ tasks: [completedTask] });

    render(<Tasks />);
    await screen.findByText("Analiza zakończona");
    await user.click(within(card("Analiza zakończona")).getByRole("button", { name: /Generuj raport/ }));

    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Raport dla zadania "Analiza zakończona" został pobrany'));
    expect(db.generatedReports).toEqual(["task-completed"]);
    expect(clickSpy).toHaveBeenCalledTimes(1);
    clickSpy.mockRestore();
  });

  it("powinien pokazać błąd, gdy backend nie wygeneruje raportu", async () => {
    const user = userEvent.setup();
    server.use(http.post(`${API_BASE_URL}/api/tasks/:id/report/generate`, () =>
      HttpResponse.json({ detail: "Atak nie został jeszcze ukończony" }, { status: 400 })));
    seed({ tasks: [completedTask] });

    render(<Tasks />);
    await user.click(await screen.findByRole("button", { name: /Generuj raport/ }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Atak nie został jeszcze ukończony"));
  });

  it("powinien usunąć zadanie z listy po kliknięciu 'Usuń'", async () => {
    const user = userEvent.setup();
    seed({ tasks: [failedTask, completedTask] });

    render(<Tasks />);
    await screen.findByText("Analiza z błędem");
    await user.click(within(card("Analiza z błędem")).getByRole("button", { name: /Usuń/ }));

    await waitFor(() => expect(screen.queryByText("Analiza z błędem")).not.toBeInTheDocument());
    expect(screen.getByText("Analiza zakończona")).toBeInTheDocument();
    expect(db.tasks.map((t) => t.id)).toEqual(["task-completed"]);
  });

  it("powinien zostawić zadanie na liście, gdy usuwanie się nie powiedzie", async () => {
    const user = userEvent.setup();
    server.use(http.delete(`${API_BASE_URL}/api/tasks/:id`, () => HttpResponse.json({ detail: "x" }, { status: 500 })));
    seed({ tasks: [completedTask] });

    render(<Tasks />);
    await user.click(await screen.findByRole("button", { name: /Usuń/ }));

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się usunąć zadania."));
    expect(screen.getByText("Analiza zakończona")).toBeInTheDocument();
  });

  it("powinien pokazać błąd, gdy nie uda się pobrać listy zadań", async () => {
    server.use(http.get(`${API_BASE_URL}/api/tasks`, () => HttpResponse.json({}, { status: 500 })));

    render(<Tasks />);

    await waitFor(() => expect(toast.error).toHaveBeenCalledWith("Nie udało się pobrać zadań."));
  });

  it("powinien pokazać parametry treningu w szczegółach zadania", async () => {
    const user = userEvent.setup();
    seed({ tasks: [{ ...completedTask, trainModel: true, trainingMode: "full", epochs: 5, learningRate: 0.001, finalLoss: 0.05, trainingDurationSeconds: 42 }] });

    render(<Tasks />);
    await user.click(await screen.findByRole("button", { name: /Zobacz szczegóły/ }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Parametry treningu")).toBeInTheDocument();
    expect(within(dialog).getByText("Pełne uczenie")).toBeInTheDocument();
    expect(within(dialog).getByText("0.001")).toBeInTheDocument();
    expect(within(dialog).getByText("42 s")).toBeInTheDocument();
  });
});
