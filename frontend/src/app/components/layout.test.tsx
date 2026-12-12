import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { router as appRouter } from "../routes";

vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }));

function renderApp(path = "/") {
  const router = createMemoryRouter(appRouter.routes, { initialEntries: [path] });
  return { user: userEvent.setup(), router, ...render(<RouterProvider router={router} />) };
}

describe("Layout - nawigacja aplikacji", () => {
  it("powinien otworzyć kreator nowej analizy na stronie głównej", async () => {
    renderApp();

    expect(await screen.findByText("Wybierz dataset")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Nowa Analiza/ })).toHaveClass("bg-blue-50");
  });

  it.each([
    [/Datasety/, "/datasets", "Zarządzaj swoimi zbiorami danych"],
    [/Zadania/, "/tasks", "Monitoruj postęp aktualnie wykonywanych analiz"],
    [/Modele/, "/custom-models", "Zarządzaj swoimi wytrenowanymi modelami (.pt)"],
  ])("link %s powinien prowadzić do %s", async (linkName, path, pageText) => {
    const { user, router } = renderApp();

    await user.click(screen.getByRole("link", { name: linkName }));

    expect(router.state.location.pathname).toBe(path);
    expect(await screen.findByText(pageText)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: linkName })).toHaveClass("bg-blue-50");
  });
});
