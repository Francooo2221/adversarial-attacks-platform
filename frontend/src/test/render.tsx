import { ReactElement } from "react";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";

export function renderWithRouter(element: ReactElement, { path = "/", routes = ["/tasks", "/datasets", "/custom-models"] } = {}) {
  const router = createMemoryRouter(
    [
      { path, element },
      ...routes.filter((r) => r !== path).map((r) => ({ path: r, element: <p>Strona {r}</p> })),
    ],
    { initialEntries: [path] },
  );
  return { user: userEvent.setup(), router, ...render(<RouterProvider router={router} />) };
}

export function renderWithUser(element: ReactElement) {
  return { user: userEvent.setup(), ...render(element) };
}
